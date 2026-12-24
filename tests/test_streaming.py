"""Testes do streaming de respostas (SSE + st.write_stream).

Cobre:
- gerador de eventos do ChatTutorStreamUseCase (ordem meta/token/done);
- formato SSE do endpoint POST /api/v1/chat/stream;
- recusa deterministica no stream sem chamar o LLM.
"""

import contextlib
import json
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document
from fastapi.testclient import TestClient

import main
from src.application.dtos import ChatRequest
from src.application.use_cases import ChatTutorStreamUseCase
from src.infrastructure.rag_service import TutorRAGService, REFUSAL_MESSAGE


class TestChatStreamUseCase:
    """Eventos produzidos pelo caso de uso de streaming."""

    def _make_rag_mock(self, events):
        rag = MagicMock()
        rag.stream_answer.return_value = iter(events)
        return rag

    def test_ordem_meta_token_done(self):
        rag = self._make_rag_mock([
            {"type": "meta", "grounded": True, "sources": [{"file": "a.pdf"}], "rewritten_query": "q"},
            {"type": "token", "content": "Ola"},
            {"type": "token", "content": " mundo"},
        ])
        repo = MagicMock()
        repo.save_message.return_value = 42

        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=repo)
        events = list(use_case.executar_stream(ChatRequest(pergunta="q", session_id="s1")))

        assert [e["type"] for e in events] == ["meta", "token", "token", "done"]
        assert events[0]["session_id"] == "s1"
        assert events[0]["grounded"] is True
        assert events[-1]["message_id"] == 42
        repo.save_message.assert_called_once()
        assert repo.save_message.call_args.kwargs["resposta"] == "Ola mundo"
        assert repo.save_message.call_args.kwargs["grounded"] is True

    def test_recusa_persiste_com_grounded_falso(self):
        rag = self._make_rag_mock([
            {"type": "meta", "grounded": False, "sources": [], "rewritten_query": "q"},
            {"type": "token", "content": REFUSAL_MESSAGE},
        ])
        repo = MagicMock()
        repo.save_message.return_value = 7

        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=repo)
        events = list(use_case.executar_stream(ChatRequest(pergunta="q", session_id="s2")))

        assert [e["type"] for e in events] == ["meta", "token", "done"]
        assert events[0]["grounded"] is False
        assert events[-1]["message_id"] == 7

    def test_falha_no_stream_vira_evento_error(self):
        rag = MagicMock()

        def boom(**kwargs):
            yield {"type": "meta", "grounded": True, "sources": [], "rewritten_query": "q"}
            raise RuntimeError("falha no LLM")

        rag.stream_answer.side_effect = boom
        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=None)

        events = list(use_case.executar_stream(ChatRequest(pergunta="q")))

        assert events[-1]["type"] == "error"
        assert "falha no LLM" in events[-1]["message"]

    def test_sem_historico_quando_repository_ausente(self):
        rag = self._make_rag_mock([
            {"type": "meta", "grounded": True, "sources": [], "rewritten_query": "q"},
            {"type": "token", "content": "ok"},
        ])
        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=None)

        events = list(use_case.executar_stream(ChatRequest(pergunta="q")))

        assert events[-1] == {"type": "done", "message_id": None}


class TestSSEEndpoint:
    """Formatado SSE do endpoint POST /api/v1/chat/stream."""

    @contextlib.contextmanager
    def _client_with_stream(self, stream_events, repo=None):
        rag = MagicMock()
        rag.stream_answer.return_value = iter(stream_events)
        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=repo)
        main.app.dependency_overrides[main.get_chat_stream_use_case] = lambda: use_case
        try:
            with TestClient(main.app) as client:
                yield client
        finally:
            main.app.dependency_overrides.pop(main.get_chat_stream_use_case, None)

    def test_formato_dos_eventos_sse(self):
        repo = MagicMock()
        repo.save_message.return_value = 99
        with self._client_with_stream([
            {"type": "meta", "grounded": True, "sources": [{"file": "a.pdf", "page": 1}], "rewritten_query": "q"},
            {"type": "token", "content": "Resposta "},
            {"type": "token", "content": "parcial."},
        ], repo=repo) as client:
            response = client.post(
                "/api/v1/chat/stream",
                json={"pergunta": "O que e blockchain?", "session_id": "s9"},
            )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        lines = [line for line in response.text.splitlines() if line.startswith("data: ")]
        events = [json.loads(line[6:]) for line in lines]

        assert [e["type"] for e in events] == ["meta", "token", "token", "done"]
        assert events[0]["session_id"] == "s9"
        assert events[0]["sources"][0]["file"] == "a.pdf"
        assert events[-1]["message_id"] == 99
        assert "".join(e["content"] for e in events if e["type"] == "token") == "Resposta parcial."

    def test_endpoint_erro_interno_vira_evento_error(self):
        rag = MagicMock()

        def boom(**kwargs):
            raise RuntimeError("queda do Ollama")
            yield  # pragma: no cover - torna a funcao um gerador

        rag.stream_answer.side_effect = boom
        use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=None)
        main.app.dependency_overrides[main.get_chat_stream_use_case] = lambda: use_case
        try:
            with TestClient(main.app) as client:
                response = client.post("/api/v1/chat/stream", json={"pergunta": "q"})
        finally:
            main.app.dependency_overrides.pop(main.get_chat_stream_use_case, None)

        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        assert events[-1]["type"] == "error"
        assert "queda do Ollama" in events[-1]["message"]


class TestStreamAnswer:
    """Gerador stream_answer do TutorRAGService (recusa sem LLM)."""

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_recusa_emite_meta_e_token_unico_sem_llm(self, mock_chat_ollama, mock_chroma, mock_embeddings):
        mock_vectorstore = MagicMock()
        mock_chroma.return_value = mock_vectorstore
        mock_vectorstore.as_retriever.return_value = MagicMock()
        doc = Document(
            page_content="Conteudo pouco relevante",
            metadata={"source": "data/01_Tecnologia_Blockchain/x.pdf", "page": 0},
        )
        mock_vectorstore.similarity_search_with_relevance_scores.return_value = [(doc, 0.05)]

        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.score_threshold = 0.25

        events = list(service.stream_answer(pergunta="Qual o preco do Bitcoin amanha?", nivel="Iniciante"))

        assert [e["type"] for e in events] == ["meta", "token"]
        assert events[0]["grounded"] is False
        assert events[0]["sources"] == []
        assert "Nao encontrei suporte suficiente" in events[1]["content"]
        # O LLM nao deve ser chamado: nem invoke nem stream.
        mock_chat_ollama.return_value.stream.assert_not_called()
        mock_chat_ollama.return_value.invoke.assert_not_called()

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_stream_emite_meta_com_fontes_e_tokens(self, mock_chat_ollama, mock_chroma, mock_embeddings):
        mock_vectorstore = MagicMock()
        mock_chroma.return_value = mock_vectorstore
        mock_vectorstore.as_retriever.return_value = MagicMock()
        doc = Document(
            page_content="O bloco carimba o hash anterior.",
            metadata={"source": "data/01_Tecnologia_Blockchain/blocos.pdf", "page": 3},
        )
        mock_vectorstore.similarity_search_with_relevance_scores.return_value = [(doc, 0.9)]

        class Chunk:
            def __init__(self, content):
                self.content = content

        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.generation_chain = MagicMock()
        service.generation_chain.stream.return_value = [Chunk("Blocos "), Chunk("encadeados.")]

        events = list(service.stream_answer(pergunta="Como blocos se encadeiam?", nivel="Iniciante"))

        assert [e["type"] for e in events] == ["meta", "token", "token"]
        assert events[0]["grounded"] is True
        assert events[0]["sources"][0]["file"] == "blocos.pdf"
        assert events[0]["sources"][0]["page"] == 4
        assert "".join(e["content"] for e in events[1:]) == "Blocos encadeados."
        service.generation_chain.stream.assert_called_once()
