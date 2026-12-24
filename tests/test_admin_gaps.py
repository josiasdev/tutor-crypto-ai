import os

from fastapi.testclient import TestClient

from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository


def _seed(repo: SQLiteChatHistoryRepository):
    repo.save_message("s1", "O que e blockchain?", "resp", "Iniciante", "Explicativo", False, [], ttft_ms=100.0, total_ms=900.0)
    repo.save_message("s1", "O que e blockchain?", "resp2", "Iniciante", "Explicativo", False, [], ttft_ms=120.0, total_ms=800.0)
    repo.save_message("s2", "Como funciona PoS?", "resp3", "Avançado", "Explicativo", True, [], ttft_ms=200.0, total_ms=1200.0)
    # feedback por nivel
    mid = repo.get_last_message_id("s2")
    repo.save_feedback("s2", mid, "util")


def test_repo_gap_report_e_metricas(tmp_path):
    repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "t.db"))
    _seed(repo)

    gaps = repo.get_gap_report(limit=10)
    assert len(gaps) == 1
    assert gaps[0]["pergunta"] == "O que e blockchain?"
    assert gaps[0]["nivel"] == "Iniciante"
    assert gaps[0]["ocorrencias"] == 2

    by_level = {r["nivel"]: r for r in repo.get_feedback_by_level()}
    assert by_level["Avançado"]["util"] == 1
    assert by_level["Iniciante"]["nao_util"] == 0

    rate = repo.get_grounded_rate()
    assert rate["total"] == 3
    assert rate["grounded"] == 1
    assert rate["not_grounded"] == 2

    latency = repo.get_latency_summary()
    assert len(latency) >= 2
    iniciante = [r for r in latency if r["nivel"] == "Iniciante"][0]
    assert iniciante["amostras"] == 2
    assert iniciante["ttft_medio_ms"] > 0


def test_admin_endpoints_protegidos_por_token(monkeypatch, tmp_path):
    import main

    repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "admin.db"))
    _seed(repo)
    monkeypatch.setattr(main, "history_repository", repo)
    monkeypatch.setenv("ADMIN_TOKEN", "segredo-teste")

    client = TestClient(main.app)

    # sem token
    r = client.get("/api/v1/admin/gaps")
    assert r.status_code == 401

    # token errado
    r = client.get("/api/v1/admin/gaps", headers={"X-Admin-Token": "errado"})
    assert r.status_code == 401

    # token correto
    r = client.get("/api/v1/admin/gaps", headers={"X-Admin-Token": "segredo-teste"})
    assert r.status_code == 200
    body = r.json()
    assert body["grounded_rate"]["not_grounded"] == 2
    assert len(body["gaps"]) == 1
    assert body["feedback_by_level"]

    # export csv
    r = client.get("/api/v1/admin/gaps/export", headers={"X-Admin-Token": "segredo-teste"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    text = r.text
    assert "gap_grounded_false" in text
    assert "feedback_por_nivel" in text
    assert "latencia" in text
    # nao deve vazar identificadores de sessao
    assert "sess-" not in text
    assert "s1" not in text.splitlines()[0]  # header only
    # nao deve conter campos pessoais
    cabecalho = text.splitlines()[0].lower()
    for campo in ("nome", "email", "e-mail", "session_id"):
        assert campo not in cabecalho


def test_admin_exige_token_configurado_no_ambiente(monkeypatch, tmp_path):
    import main

    repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "admin2.db"))
    monkeypatch.setattr(main, "history_repository", repo)
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)

    client = TestClient(main.app)
    r = client.get("/api/v1/admin/gaps", headers={"X-Admin-Token": "qualquer"})
    assert r.status_code == 503
    assert "ADMIN_TOKEN" in r.json().get("detail", "")
