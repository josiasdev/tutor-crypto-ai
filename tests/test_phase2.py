import os
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.application.dtos import ChatRequest, ChatResponse
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository
from src.infrastructure.rag_service import TutorRAGService


class TestDTOCompatibilidade:
    def test_request_aceita_alias_question_level(self):
        req = ChatRequest(question="O que e blockchain?", level="Avançado", mode="Socrático")
        assert req.pergunta == "O que e blockchain?"
        assert req.nivel == "Avançado"
        assert req.mode == "Socrático"

    def test_request_mantem_contrato_antigo(self):
        req = ChatRequest(pergunta="O que e Bitcoin?", nivel="Iniciante")
        assert req.pergunta == "O que e Bitcoin?"
        assert req.nivel == "Iniciante"
        assert req.mode == "Explicativo"

    def test_response_campos_novos_com_defaults(self):
        resp = ChatResponse(resposta="ok")
        assert resp.resposta == "ok"
        assert resp.answer == "ok"
        assert resp.grounded is False
        assert resp.sources == []


class TestPromptAdaptativo:
    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_prompt_contem_regras_de_nivel_e_modo(self, mock_chat_ollama, mock_chroma, mock_embeddings):
        mock_chroma.return_value.as_retriever.return_value = MagicMock()
        service = TutorRAGService(chroma_path="fake_crypto_db")
        prompt_text = service.prompt.messages[0].prompt.template.lower()

        assert "iniciante" in prompt_text
        assert "avancado" in prompt_text or "avançado" in prompt_text
        assert "socratico" in prompt_text or "socrático" in prompt_text
        assert "nao faca previsoes de preco" in prompt_text or "não faça previsões de preço" in prompt_text


class TestSQLiteHistorico:
    def test_salvar_e_recuperar_historico(self, tmp_path):
        db_path = tmp_path / "sessions.db"
        repo = SQLiteChatHistoryRepository(db_path=str(db_path))

        repo.save_message(
            session_id="sess-1",
            pergunta="Pergunta 1",
            resposta="Resposta 1",
            nivel="Iniciante",
            mode="Explicativo",
            grounded=True,
            sources=[{"file": "a.pdf", "page": 1, "axis": "01_Tecnologia_Blockchain", "score": 0.9}],
        )

        msgs = repo.get_messages("sess-1")
        assert len(msgs) == 1
        assert msgs[0]["pergunta"] == "Pergunta 1"
        assert msgs[0]["grounded"] is True
        assert msgs[0]["sources"][0]["file"] == "a.pdf"

    def test_feedback_e_limpeza(self, tmp_path):
        db_path = tmp_path / "sessions.db"
        repo = SQLiteChatHistoryRepository(db_path=str(db_path))
        msg_id = repo.save_message("sess-2", "P", "R", "Iniciante", "Explicativo", False, [])
        fb_id = repo.save_feedback("sess-2", msg_id, "util", "bom")
        assert fb_id > 0
        msgs = repo.get_messages("sess-2")
        assert msgs[0]["feedback"] == "util"
        repo.clear_session("sess-2")
        assert repo.get_messages("sess-2") == []


class TestEndpointsFase2:
    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("ok", "degraded")
        assert "chroma" in data
        assert "ollama" in data

    def test_session_messages_e_feedback(self, monkeypatch, tmp_path):
        # Usa app real mas com repositorio isolado
        import main
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "test.db"))
        monkeypatch.setattr(main, "history_repository", repo)

        # cria mensagem diretamente
        msg_id = repo.save_message("sess-test", "Pergunta", "Resposta", "Iniciante", "Explicativo", True, [])

        client = TestClient(main.app)
        r = client.get("/api/v1/sessions/sess-test/messages")
        assert r.status_code == 200
        data = r.json()
        assert data["session_id"] == "sess-test"
        assert len(data["messages"]) == 1

        r2 = client.post("/api/v1/feedback", json={"session_id": "sess-test", "message_id": msg_id, "rating": "util"})
        assert r2.status_code == 200
        assert r2.json()["status"] == "ok"

        r3 = client.delete("/api/v1/sessions/sess-test")
        assert r3.status_code == 200
        r4 = client.get("/api/v1/sessions/sess-test/messages")
        assert r4.json()["messages"] == []
