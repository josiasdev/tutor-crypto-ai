import pytest
from fastapi.testclient import TestClient

from src.application.dtos import SurveyRequest
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository


def test_survey_request_rejeita_sem_consentimento():
    with pytest.raises(Exception):
        SurveyRequest(
            consent_accepted=False,
            survey_type="session",
            clarity_score=4,
            usability_score=4,
            trust_score=4,
        )


def test_survey_request_valida_notas_likert():
    with pytest.raises(Exception):
        SurveyRequest(
            consent_accepted=True,
            survey_type="session",
            clarity_score=6,
            usability_score=4,
            trust_score=4,
        )


def test_survey_request_modulo_exige_module_id():
    with pytest.raises(Exception):
        SurveyRequest(
            consent_accepted=True,
            survey_type="module",
            clarity_score=4,
            usability_score=4,
            trust_score=4,
        )


def test_repository_salva_survey_anonimo_e_deduplica(tmp_path):
    repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "test.db"))
    assert repo.survey_already_answered(repo._survey_session_ref("sess-1"), "session") is False

    saved = repo.save_survey_response(
        survey_type="session",
        module_id=None,
        consent_accepted=True,
        clarity_score=5,
        usability_score=4,
        trust_score=5,
        session_id="sess-1",
    )
    assert saved["id"] > 0
    assert repo.survey_already_answered(repo._survey_session_ref("sess-1"), "session") is True
    # outro tipo/modulo nao deve conflitar
    assert repo.survey_already_answered(repo._survey_session_ref("sess-1"), "module", "modulo_1") is False


def test_endpoint_survey_registra_e_bloqueia_duplicado(monkeypatch, tmp_path):
    # usa DB isolado
    import main

    repo = SQLiteChatHistoryRepository(db_path=str(tmp_path / "survey.db"))
    monkeypatch.setattr(main, "history_repository", repo)
    client = TestClient(main.app)

    payload = {
        "consent_accepted": True,
        "survey_type": "session",
        "clarity_score": 4,
        "usability_score": 4,
        "trust_score": 5,
        "session_id": "sessao-abc",
    }
    r1 = client.post("/api/v1/survey", json=payload)
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["status"] == "ok"
    assert body1["survey_id"] > 0

    r2 = client.post("/api/v1/survey", json=payload)
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["status"] == "already_answered"

    # garante que nao armazenou session_id em claro
    with repo._connect() as conn:
        row = conn.execute("SELECT session_ref FROM survey_responses").fetchone()
    assert row["session_ref"] != "sessao-abc"
    assert len(row["session_ref"]) == 24


def test_survey_persiste_apos_reinicio_do_repositorio(tmp_path):
    db_path = str(tmp_path / "persist.db")
    repo = SQLiteChatHistoryRepository(db_path=db_path)
    repo.save_survey_response(
        survey_type="session",
        module_id=None,
        consent_accepted=True,
        clarity_score=4,
        usability_score=5,
        trust_score=4,
        session_id="sessao-persist",
    )

    # simula reinicio do app/processo
    repo2 = SQLiteChatHistoryRepository(db_path=db_path)
    assert repo2.survey_already_answered(repo2._survey_session_ref("sessao-persist"), "session") is True
    with repo2._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0]
    assert count == 1
