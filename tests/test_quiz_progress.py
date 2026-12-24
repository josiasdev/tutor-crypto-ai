"""Testes da Etapa 5: micro-quiz diagnostico e progresso por modulo."""

import json
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document

import main
from src.application.dtos import QuizAnswerRequest, QuizGenerateRequest
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository
from src.infrastructure.quiz_service import (
    MODULOS,
    TutorQuizService,
    parse_quiz_json,
)

VALID_QUIZ = {
    "question": "O que prova a posse da chave privada?",
    "options": {"A": "Assinatura digital", "B": "Hash do bloco", "C": "Endereço público", "D": "Taxa de rede"},
    "correct_option": "A",
    "explanation": "A assinatura e gerada com a chave privada e verificada com a publica.",
}


class TestParseQuizJson:
    def test_json_cru(self):
        dados = parse_quiz_json(json.dumps(VALID_QUIZ))

        assert dados["question"] == VALID_QUIZ["question"]
        assert dados["correct_option"] == "A"
        assert len(dados["options"]) == 4

    def test_json_envolto_em_cerca_de_codigo(self):
        raw = "```json\n" + json.dumps(VALID_QUIZ) + "\n```"

        dados = parse_quiz_json(raw)

        assert dados["question"] == VALID_QUIZ["question"]

    def test_json_com_texto_ao_redor(self):
        raw = "Aqui esta a pergunta:\n" + json.dumps(VALID_QUIZ) + "\nEspero que ajude."

        dados = parse_quiz_json(raw)

        assert dados["correct_option"] == "A"

    def test_resposta_sem_json_levanta_erro(self):
        with pytest.raises(ValueError):
            parse_quiz_json("nao tenho json aqui")

    def test_json_incompleto_levanta_erro(self):
        with pytest.raises(ValueError):
            parse_quiz_json('{"question": "x", "options": {"A": "a"}')

    def test_alternativas_erradas_levantam_erro(self):
        payload = dict(VALID_QUIZ, options={"A": "a", "B": "b", "C": "c"})
        with pytest.raises(ValueError):
            parse_quiz_json(json.dumps(payload))

    def test_correct_option_invalida_levanta_erro(self):
        payload = dict(VALID_QUIZ, correct_option="Z")
        with pytest.raises(ValueError):
            parse_quiz_json(json.dumps(payload))


class TestTutorQuizService:
    def _make_service(self, resposta_llm=None):
        rag = MagicMock()
        rag.vectorstore.similarity_search.return_value = [
            Document(
                page_content="A chave privada assina transacoes e nunca deve ser compartilhada.",
                metadata={"source": "data/02_Criptomoedas/chaves.pdf", "page": 4, "axis": "02_Criptomoedas"},
            ),
            Document(
                page_content="A chave publica deriva o endereco da carteira.",
                metadata={"source": "data/02_Criptomoedas/chaves.pdf", "page": 5, "axis": "02_Criptomoedas"},
            ),
        ]
        service = TutorQuizService(rag_service=rag)
        service.chain = MagicMock()
        service.chain.invoke.return_value = resposta_llm or json.dumps(VALID_QUIZ)
        return service, rag

    def test_gerar_quiz_registra_e_omite_resposta(self):
        service, rag = self._make_service()

        payload = service.gerar_quiz("modulo_3", "Iniciante")

        assert payload["quiz_id"]
        assert payload["module_id"] == "modulo_3"
        assert payload["question"] == VALID_QUIZ["question"]
        assert "correct_option" not in payload
        assert payload["sources"][0]["file"] == "chaves.pdf"
        # Registro do servidor mantem a resposta correta.
        registrado = service._registry[payload["quiz_id"]]
        assert registrado["correct_option"] == "A"
        # Recuperacao filtrada pelo eixo do modulo.
        _args, kwargs = rag.vectorstore.similarity_search.call_args
        assert kwargs["filter"] == {"axis": MODULOS["modulo_3"]["axis"]}

    def test_gerar_quiz_com_modulo_desconhecido(self):
        service, _ = self._make_service()
        with pytest.raises(ValueError):
            service.gerar_quiz("modulo_9", "Iniciante")

    def test_gerar_quiz_sem_chunks_levanta_erro(self):
        service, rag = self._make_service()
        rag.vectorstore.similarity_search.return_value = []
        with pytest.raises(ValueError):
            service.gerar_quiz("modulo_1", "Iniciante")

    def test_recuperar_chunks_fallback_para_base_legada(self):
        """Sem metadado de eixo, filtra os candidatos pelo caminho do arquivo."""
        service, rag = self._make_service()
        legado = [
            Document(
                page_content="Proof of Work exige trabalho computacional.",
                metadata={"source": "/app/data/01_Tecnologia_Blockchain/pow.pdf", "page": 1},
            ),
            Document(
                page_content="Carteira guarda chaves.",
                metadata={"source": "/app/data/02_Criptomoedas/carteiras.pdf", "page": 2},
            ),
        ]
        # 1a chamada (com filtro) volta vazia; 2a chamada (sem filtro) volta os legados.
        rag.vectorstore.similarity_search.side_effect = [[], legado]

        docs = service._recuperar_chunks("modulo_2")

        assert len(docs) == 1
        assert "Proof of Work" in docs[0].page_content
        assert rag.vectorstore.similarity_search.call_count == 2

    def test_gerar_quiz_reperte_quando_json_invalido(self):
        service, _ = self._make_service(resposta_llm="sem json")
        with pytest.raises(ValueError):
            service.gerar_quiz("modulo_1", "Iniciante")
        assert service.chain.invoke.call_count == 2

    def test_responder_quiz_valida_e_retorna_correcao(self):
        service, _ = self._make_service()
        payload = service.gerar_quiz("modulo_3", "Iniciante")

        correto = service.responder_quiz(payload["quiz_id"], "A")
        errado = service.responder_quiz(payload["quiz_id"], "C")

        assert correto["correct"] is True
        assert errado["correct"] is False
        assert errado["correct_option"] == "A"
        assert errado["explanation"]

    def test_responder_quiz_desconhecido_levanta_keyerror(self):
        service, _ = self._make_service()
        with pytest.raises(KeyError):
            service.responder_quiz("inexistente", "A")


class TestProgressoSQLite:
    def test_registrar_e_consultar_progresso(self, tmp_path):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "quiz.db"))

        repo.record_quiz_attempt("s1", "modulo_1", correct=True)
        repo.record_quiz_attempt("s1", "modulo_1", correct=False)
        repo.record_quiz_attempt("s1", "modulo_2", correct=True)

        progresso = repo.get_progress("s1")

        assert len(progresso) == 2
        mod1 = next(p for p in progresso if p["module_id"] == "modulo_1")
        assert mod1["attempts"] == 2
        assert mod1["correct_answers"] == 1
        assert mod1["completed"] is True

    def test_progresso_sem_acerto_fica_pendente(self, tmp_path):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "quiz.db"))

        repo.record_quiz_attempt("s1", "modulo_4", correct=False)

        progresso = repo.get_progress("s1")
        assert progresso[0]["completed"] is False
        assert progresso[0]["attempts"] == 1

    def test_progresso_isolado_por_sessao(self, tmp_path):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "quiz.db"))
        repo.record_quiz_attempt("s1", "modulo_1", correct=True)

        assert repo.get_progress("s2") == []


class TestEndpointsQuiz:
    @pytest.fixture
    def quiz_service_mock(self):
        service = MagicMock()
        service.gerar_quiz.return_value = {
            "quiz_id": "q123",
            "module_id": "modulo_1",
            "question": "O que e um bloco?",
            "options": {"A": "a", "B": "b", "C": "c", "D": "d"},
            "sources": [],
        }
        service.responder_quiz.return_value = {
            "correct": True,
            "correct_option": "B",
            "explanation": "O bloco encadeia o hash anterior.",
            "sources": [],
        }
        return service

    def test_gerar_quiz(self, client, quiz_service_mock):
        main.app.dependency_overrides[main.get_quiz_service] = lambda: quiz_service_mock
        try:
            response = client.post(
                "/api/v1/quiz/generate",
                json={"module_id": "modulo_1", "level": "Avançado"},
            )
        finally:
            main.app.dependency_overrides.pop(main.get_quiz_service, None)

        assert response.status_code == 200
        data = response.json()
        assert data["quiz_id"] == "q123"
        assert "correct_option" not in data
        quiz_service_mock.gerar_quiz.assert_called_once_with("modulo_1", "Avançado")

    def test_gerar_quiz_modulo_invalido(self, client, quiz_service_mock):
        quiz_service_mock.gerar_quiz.side_effect = ValueError("Modulo desconhecido: modulo_9")
        main.app.dependency_overrides[main.get_quiz_service] = lambda: quiz_service_mock
        try:
            response = client.post(
                "/api/v1/quiz/generate",
                json={"module_id": "modulo_9"},
            )
        finally:
            main.app.dependency_overrides.pop(main.get_quiz_service, None)

        assert response.status_code == 422

    def test_responder_quiz_persiste_progresso(self, client, quiz_service_mock, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "api_quiz.db"))
        monkeypatch.setattr(main, "history_repository", repo)
        main.app.dependency_overrides[main.get_quiz_service] = lambda: quiz_service_mock
        try:
            response = client.post(
                "/api/v1/quiz/answer",
                json={
                    "session_id": "s1",
                    "module_id": "modulo_1",
                    "quiz_id": "q123",
                    "selected_option": "b",
                },
            )
        finally:
            main.app.dependency_overrides.pop(main.get_quiz_service, None)

        assert response.status_code == 200
        data = response.json()
        assert data["correct"] is True
        assert data["correct_option"] == "B"
        assert data["progress"]["attempts"] == 1
        assert data["progress"]["completed"] is True

        progresso = repo.get_progress("s1")
        assert progresso and progresso[0]["module_id"] == "modulo_1"

    def test_responder_quiz_invalido_rejeita_alternativa(self):
        with pytest.raises(Exception):
            QuizAnswerRequest(
                session_id="s1",
                module_id="modulo_1",
                quiz_id="q1",
                selected_option="E",
            )

    def test_responder_quiz_inexistente_retorna_404(self, client, quiz_service_mock):
        quiz_service_mock.responder_quiz.side_effect = KeyError("q1")
        main.app.dependency_overrides[main.get_quiz_service] = lambda: quiz_service_mock
        try:
            response = client.post(
                "/api/v1/quiz/answer",
                json={
                    "session_id": "s1",
                    "module_id": "modulo_1",
                    "quiz_id": "q1",
                    "selected_option": "A",
                },
            )
        finally:
            main.app.dependency_overrides.pop(main.get_quiz_service, None)

        assert response.status_code == 404

    def test_endpoint_progresso(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "api_progress.db"))
        repo.record_quiz_attempt("s1", "modulo_2", correct=True)
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.get("/api/v1/progress/s1")

        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "s1"
        assert data["modules"][0]["module_id"] == "modulo_2"
        assert data["modules"][0]["correct_answers"] == 1

    def test_request_generate_normaliza_nivel(self):
        req = QuizGenerateRequest(module_id="modulo_1", level="Avancado")
        assert req.level == "Avançado"

        req = QuizGenerateRequest(module_id="modulo_1", level="outro")
        assert req.level == "Iniciante"
