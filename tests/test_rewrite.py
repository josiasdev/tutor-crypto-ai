"""Testes da Etapa 2: reescrita condicional de consulta e citacoes literais."""

from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from src.application.dtos import ChatRequest, ChatResponse
from src.application.use_cases import ChatTutorUseCase, ChatTutorStreamUseCase, _historico_recente
from src.infrastructure.rag_service import (
    TutorRAGService,
    _source_from_doc,
    truncar_excerpt,
)


HISTORICO = [
    {"pergunta": "O que e Proof of Work?", "resposta": "Proof of Work e um consenso que exige trabalho computacional."},
]


def _make_service():
    with patch("src.infrastructure.rag_service.OllamaEmbeddings"), \
         patch("src.infrastructure.rag_service.Chroma") as mock_chroma, \
         patch("src.infrastructure.rag_service.ChatOllama"):
        mock_chroma.return_value.as_retriever.return_value = MagicMock()
        return TutorRAGService(chroma_path="fake_crypto_db")


class TestReescritaCondicional:
    def test_pula_sem_historico(self):
        service = _make_service()
        service.rewrite_chain = MagicMock()

        resultado = service._rewrite_query("E no Ethereum?", history=None)

        assert resultado == "E no Ethereum?"
        service.rewrite_chain.invoke.assert_not_called()

    def test_pula_com_pergunta_longa(self):
        service = _make_service()
        service.rewrite_chain = MagicMock()

        pergunta = "Qual a diferença técnica entre Proof of Work e Proof of Stake em termos de segurança?"
        resultado = service._rewrite_query(pergunta, history=HISTORICO)

        assert resultado == pergunta
        service.rewrite_chain.invoke.assert_not_called()

    def test_reescreve_pergunta_curta_dependente(self):
        service = _make_service()
        service.rewrite_chain = MagicMock()
        service.rewrite_chain.invoke.return_value = "  Como o Proof of Work se relaciona com o Ethereum?  "

        resultado = service._rewrite_query("E no Ethereum?", history=HISTORICO)

        assert resultado == "Como o Proof of Work se relaciona com o Ethereum?"
        service.rewrite_chain.invoke.assert_called_once()
        payload = service.rewrite_chain.invoke.call_args.args[0]
        assert "Proof of Work" in payload["historico"]
        assert payload["pergunta"] == "E no Ethereum?"

    def test_desabilitado_por_variavel_de_ambiente(self, monkeypatch):
        monkeypatch.setenv("RAG_REWRITE_ENABLED", "false")
        service = _make_service()
        service.rewrite_chain = MagicMock()

        resultado = service._rewrite_query("E no Ethereum?", history=HISTORICO)

        assert resultado == "E no Ethereum?"
        service.rewrite_chain.invoke.assert_not_called()

    def test_falha_na_reescrita_retorna_pergunta_original(self):
        service = _make_service()
        service.rewrite_chain = MagicMock()
        service.rewrite_chain.invoke.side_effect = RuntimeError("ollama fora")

        resultado = service._rewrite_query("E no Ethereum?", history=HISTORICO)

        assert resultado == "E no Ethereum?"

    def test_historico_recente_limita_e_normaliza(self):
        repo = MagicMock()
        repo.get_messages.return_value = [
            {"pergunta": f"q{i}", "resposta": f"r{i}"} for i in range(6)
        ]

        historico = _historico_recente(repo, "s1", limit=4)

        assert len(historico) == 4
        assert historico[0]["pergunta"] == "q2"
        assert historico[-1]["pergunta"] == "q5"

    def test_historico_vazio_quando_repo_sem_mensagens(self):
        repo = MagicMock()
        repo.get_messages.return_value = None
        assert _historico_recente(repo, "s1") == []

        assert _historico_recente(None, "s1") == []


class TestCitacaoLiteral:
    def test_truncar_excerpt_dentro_do_limite(self):
        assert truncar_excerpt("texto curto") == "texto curto"

    def test_truncar_excerpt_corta_em_limpeza(self):
        texto = ("palavra " * 200).strip()
        resultado = truncar_excerpt(texto, limite=100)

        assert len(resultado) <= 103  # inclui reticencias
        assert resultado.endswith("...")
        # Nao deve cortar no meio da ultima palavra.
        assert not resultado[:-3].endswith("palavra") or resultado.endswith("palavra...")

    def test_source_inclui_excerpt_e_score(self):
        doc = Document(
            page_content="Trecho literal recuperado do chunk sobre blockchain. " * 20,
            metadata={"source": "data/01_Tecnologia_Blockchain/blocos.pdf", "page": 2, "axis": "01_Tecnologia_Blockchain"},
        )

        fonte = _source_from_doc(doc, score=0.81234)

        assert fonte["file"] == "blocos.pdf"
        assert fonte["page"] == 3
        assert fonte["axis"] == "01_Tecnologia_Blockchain"
        assert fonte["score"] == 0.8123
        assert fonte["excerpt"]
        assert len(fonte["excerpt"]) <= 453
        assert fonte["excerpt"].startswith("Trecho literal recuperado")


class TestHistoricoNoCasoDeUso:
    def test_rico_recebe_historico_da_sessao(self):
        class StubRAG:
            def __init__(self):
                self.chamada = None

            def gerar_resposta_com_fontes(self, pergunta, nivel, mode="Explicativo", history=None):
                self.chamada = {"pergunta": pergunta, "history": history}
                return {"answer": "ok", "sources": [], "grounded": True}

        repo = MagicMock()
        repo.get_messages.return_value = [
            {"pergunta": "O que e hash?", "resposta": "Resumo criptografico."},
        ]
        rag = StubRAG()
        use_case = ChatTutorUseCase(rag_service=rag, history_repository=repo)

        response = use_case.executar(ChatRequest(pergunta="E no Ethereum?", session_id="s1"))

        assert isinstance(response, ChatResponse)
        assert rag.chamada["history"] == [
            {"pergunta": "O que e hash?", "resposta": "Resumo criptografico."},
        ]

    def test_stream_recebe_historico_da_sessao(self):
        rag = MagicMock()
        rag.stream_answer.return_value = iter([
            {"type": "meta", "grounded": True, "sources": [], "rewritten_query": "q"},
            {"type": "token", "content": "ok"},
        ])
        repo = MagicMock()
        repo.get_messages.return_value = [
            {"pergunta": "O que e hash?", "resposta": "Resumo criptografico."},
        ]
        repo.save_message.return_value = 1

        stream_use_case = ChatTutorStreamUseCase(rag_service=rag, history_repository=repo)
        events = list(stream_use_case.executar_stream(ChatRequest(pergunta="E no Ethereum?", session_id="s1")))

        assert events[-1]["type"] == "done"
        kwargs = rag.stream_answer.call_args.kwargs
        assert kwargs["history"] == [
            {"pergunta": "O que e hash?", "resposta": "Resumo criptografico."},
        ]


class TestStreamUsaConsultaReescrita:
    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_recuperacao_usa_query_autocontida(self, mock_chat_ollama, mock_chroma, mock_embeddings):
        mock_vectorstore = MagicMock()
        mock_chroma.return_value = mock_vectorstore
        mock_vectorstore.as_retriever.return_value = MagicMock()
        doc = Document(
            page_content="Ethereum usa conta com saldo global.",
            metadata={"source": "data/01_Tecnologia_Blockchain/evm.pdf", "page": 1},
        )
        mock_vectorstore.similarity_search_with_relevance_scores.return_value = [(doc, 0.9)]

        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.rewrite_chain = MagicMock()
        service.rewrite_chain.invoke.return_value = "Como funciona o modelo de contas do Ethereum?"
        service.generation_chain = MagicMock()
        service.generation_chain.stream.return_value = ["Resposta"]

        events = list(service.stream_answer(
            pergunta="E no Ethereum?",
            nivel="Iniciante",
            history=HISTORICO,
        ))

        consulta = mock_vectorstore.similarity_search_with_relevance_scores.call_args.args[0]
        assert consulta == "Como funciona o modelo de contas do Ethereum?"
        assert events[0]["rewritten_query"] == consulta
        assert service.generation_chain.stream.call_args.args[0]["input"] == consulta
