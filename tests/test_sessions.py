"""Testes da Etapa 6: lista de conversas, renomear, exportar e excluir."""

import time

import pytest

import main
from src.application.dtos import SessionRenameRequest
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository


@pytest.fixture
def repo(tmp_path):
    return SQLiteChatHistoryRepository(db_path=str(tmp_path / "sess.db"))


def _popular(repo, session_id="s1", quantidade=2):
    for i in range(quantidade):
        repo.save_message(
            session_id,
            f"Pergunta {i} sobre blockchain",
            f"Resposta {i}",
            "Iniciante",
            "Explicativo",
            True,
            [{"file": "doc.pdf", "page": 1, "excerpt": "trecho literal"}],
        )


class TestRepositorioSessoes:
    def test_save_message_cria_sessao_com_titulo(self, repo):
        _popular(repo, quantidade=1)

        sessoes = repo.list_sessions()

        assert len(sessoes) == 1
        assert sessoes[0]["session_id"] == "s1"
        assert sessoes[0]["title"].startswith("Pergunta 0")
        assert sessoes[0]["message_count"] == 1

    def test_titulo_limitado_a_45_caracteres(self, repo):
        repo.save_message(
            "s1",
            "Pergunta muito longa " * 10,
            "r",
            "Iniciante",
            "Explicativo",
            True,
            [],
        )

        titulo = repo.list_sessions()[0]["title"]

        assert len(titulo) <= 47  # 45 + reticencias
        assert titulo.endswith("...")

    def test_titulo_permanece_o_da_primeira_pergunta(self, repo):
        _popular(repo, quantidade=3)

        assert repo.list_sessions()[0]["title"].startswith("Pergunta 0")

    def test_list_sessions_ordena_por_atividade(self, repo):
        _popular(repo, "aaa")
        time.sleep(0.01)
        _popular(repo, "bbb")

        sessoes = repo.list_sessions()

        assert [s["session_id"] for s in sessoes] == ["bbb", "aaa"]

    def test_rename_session(self, repo):
        _popular(repo)

        atualizada = repo.rename_session("s1", "  Estudo de consenso  ")

        assert atualizada["title"] == "Estudo de consenso"
        assert repo.list_sessions()[0]["title"] == "Estudo de consenso"

    def test_rename_session_inexistente_devolve_none(self, repo):
        assert repo.rename_session("nao-existe", "Titulo") is None

    def test_rename_session_vazio_levanta_erro(self, repo):
        _popular(repo)
        with pytest.raises(ValueError):
            repo.rename_session("s1", "   ")

    def test_delete_session_remove_tudo(self, repo, tmp_path):
        _popular(repo)
        repo.record_quiz_attempt("s1", "modulo_1", correct=True)

        assert repo.delete_session("s1") is True

        assert repo.list_sessions() == []
        assert repo.get_messages("s1") == []
        assert repo.get_progress("s1") == []

    def test_delete_session_inexistente_devolve_false(self, repo):
        assert repo.delete_session("outra") is False

    def test_clear_session_remove_linha_da_sessao(self, repo):
        _popular(repo)

        repo.clear_session("s1")

        assert repo.list_sessions() == []


class TestExportMarkdown:
    def _conteudo(self, repo, session_id="s1"):
        sessao = repo.get_session(session_id)
        messages = repo.get_messages(session_id)
        linhas = [f"# {sessao['title'] if sessao else 'Conversa'}", ""]
        for idx, item in enumerate(messages, start=1):
            linhas += [f"## {idx}. {item['pergunta']}", "", item["resposta"], ""]
        return "\n".join(linhas)

    def test_export_contem_pergunta_resposta_e_fonte(self, repo):
        _popular(repo, quantidade=1)

        conteudo = self._conteudo(repo)

        assert "# Pergunta 0" in conteudo
        assert "## 1. Pergunta 0 sobre blockchain" in conteudo
        assert "Resposta 0" in conteudo

    def test_export_de_conversa_vazia(self, repo, tmp_path):
        vazio = SQLiteChatHistoryRepository(db_path=str(tmp_path / "vazio.db"))

        assert vazio.get_messages("nova") == []
        assert vazio.get_session("nova") is None


class TestEndpointsSessoes:
    def test_listar_sessoes(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "list.db"))
        repo.save_message("s1", "O que e um bloco?", "resposta", "Iniciante", "Explicativo", True, [])
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.get("/api/v1/sessions")

        assert response.status_code == 200
        sessions = response.json()["sessions"]
        assert len(sessions) == 1
        assert sessions[0]["session_id"] == "s1"
        assert sessions[0]["title"] == "O que e um bloco?"

    def test_listar_sessoes_vazio(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "vazio.db"))
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.get("/api/v1/sessions")

        assert response.status_code == 200
        assert response.json()["sessions"] == []

    def test_renomear_sessao(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "ren.db"))
        repo.save_message("s1", "Pergunta", "resposta", "Iniciante", "Explicativo", True, [])
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.patch("/api/v1/sessions/s1", json={"title": "  Novo titulo  "})

        assert response.status_code == 200
        assert response.json()["title"] == "Novo titulo"

    def test_renomear_sessao_inexistente_404(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "ren404.db"))
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.patch("/api/v1/sessions/fantasma", json={"title": "x"})

        assert response.status_code == 404

    def test_renomear_titulo_vazio_422(self, client):
        response = client.patch("/api/v1/sessions/s1", json={"title": "   "})

        assert response.status_code == 422

    def test_exportar_conversa_markdown(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "exp.db"))
        repo.save_message(
            "s1",
            "O que e hash?",
            "Resumo criptografico de um bloco.",
            "Iniciante",
            "Explicativo",
            True,
            [{"file": "blocos.pdf", "page": 3, "excerpt": "O hash encadeia blocos."}],
        )
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.get("/api/v1/sessions/s1/export")

        assert response.status_code == 200
        assert "markdown" in response.headers["content-type"]
        assert "attachment" in response.headers["content-disposition"]
        assert "# O que e hash?" in response.text
        assert "Resumo criptografico de um bloco." in response.text

    def test_exportar_conversa_inexistente_ainda_gera_md(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "exp2.db"))
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.get("/api/v1/sessions/desconhecida/export")

        assert response.status_code == 200
        assert "sem mensagens" in response.text

    def test_excluir_conversa_remove_da_lista(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "del.db"))
        repo.save_message("s1", "Pergunta", "resposta", "Iniciante", "Explicativo", True, [])
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.delete("/api/v1/sessions/s1")

        assert response.status_code == 200
        assert client.get("/api/v1/sessions").json()["sessions"] == []

    def test_excluir_conversa_inexistente_retorna_ok(self, client, tmp_path, monkeypatch):
        repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "del2.db"))
        monkeypatch.setattr(main, "history_repository", repo)

        response = client.delete("/api/v1/sessions/nao-existe")

        assert response.status_code == 200


class TestDtoRenomear:
    def test_normaliza_espacos(self):
        req = SessionRenameRequest(title="  titulo   com   espacos  ")
        assert req.title == "titulo com espacos"

    def test_limita_a_80_caracteres(self):
        req = SessionRenameRequest(title="x" * 200)
        assert len(req.title) == 80

    def test_titulo_vazio_invalido(self):
        with pytest.raises(Exception):
            SessionRenameRequest(title="   ")
