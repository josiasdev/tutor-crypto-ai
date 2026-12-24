import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional


class SQLiteChatHistoryRepository:
    def __init__(self, db_path: str = None):
        default_path = os.getenv("SQLITE_DB_PATH", "data/tutor_sessions.db")
        self.db_path = str(db_path or default_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    pergunta TEXT NOT NULL,
                    resposta TEXT NOT NULL,
                    nivel TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    grounded INTEGER NOT NULL DEFAULT 0,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    feedback TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    message_id INTEGER,
                    rating TEXT NOT NULL,
                    comment TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS module_progress (
                    session_id TEXT NOT NULL,
                    module_id TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    correct_answers INTEGER NOT NULL DEFAULT 0,
                    completed INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (session_id, module_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS survey_responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    survey_type TEXT NOT NULL,
                    module_id TEXT,
                    consent_accepted INTEGER NOT NULL,
                    clarity_score INTEGER NOT NULL,
                    usability_score INTEGER NOT NULL,
                    trust_score INTEGER NOT NULL,
                    sus_score REAL,
                    session_ref TEXT
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_survey_ref ON survey_responses(session_ref, survey_type, module_id)")
            conn.commit()

    @staticmethod
    def _titulo_de_pergunta(pergunta: str, limite: int = 45) -> str:
        titulo = " ".join(str(pergunta or "").split())
        if len(titulo) <= limite:
            return titulo
        return titulo[:limite].rsplit(" ", 1)[0] + "..."

    def ensure_session(self, session_id: str, title: Optional[str] = None) -> None:
        """Garante a linha da sessao e atualiza o titulo quando informado."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (session_id, title or "", now, now),
            )
            if title:
                conn.execute(
                    "UPDATE sessions SET title = ? WHERE session_id = ? AND title = ''",
                    (title, session_id),
                )
            conn.commit()

    def save_message(self, session_id: str, pergunta: str, resposta: str, nivel: str, mode: str, grounded: bool, sources: List[Dict[str, Any]]) -> int:
        created_at = datetime.now(timezone.utc).isoformat()
        sources_json = json.dumps(sources or [], ensure_ascii=False)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO messages (session_id, pergunta, resposta, nivel, mode, grounded, sources_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, pergunta, resposta, nivel, mode, 1 if grounded else 0, sources_json, created_at),
            )
            # Cria/atualiza a sessao com o titulo derivado da primeira pergunta.
            titulo = self._titulo_de_pergunta(pergunta)
            conn.execute(
                """
                INSERT INTO sessions (session_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (session_id, titulo, created_at, created_at),
            )
            conn.execute(
                "UPDATE sessions SET title = ? WHERE session_id = ? AND title = ''",
                (titulo, session_id),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, pergunta, resposta, nivel, mode, grounded, sources_json, feedback, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY id ASC
                """,
                (session_id,),
            ).fetchall()

        messages = []
        for row in rows:
            try:
                sources = json.loads(row["sources_json"] or "[]")
            except Exception:
                sources = []
            messages.append({
                "id": row["id"],
                "session_id": row["session_id"],
                "pergunta": row["pergunta"],
                "resposta": row["resposta"],
                "nivel": row["nivel"],
                "mode": row["mode"],
                "grounded": bool(row["grounded"]),
                "sources": sources,
                "feedback": row["feedback"],
                "created_at": row["created_at"],
            })
        return messages

    def clear_session(self, session_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM feedback WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            conn.commit()

    def list_sessions(self) -> List[Dict[str, Any]]:
        """Lista as conversas ordenadas pela ultima atividade."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.session_id, s.title, s.created_at, s.updated_at,
                       (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.session_id) AS message_count
                FROM sessions s
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        return [
            {
                "session_id": row["session_id"],
                "title": row["title"] or "Conversa sem titulo",
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "message_count": int(row["message_count"]),
            }
            for row in rows
        ]

    def rename_session(self, session_id: str, title: str) -> Optional[Dict[str, Any]]:
        """Renomeia a sessao; devolve None quando ela nao existe."""
        novo_titulo = " ".join(str(title or "").split())[:80]
        if not novo_titulo:
            raise ValueError("O titulo nao pode ficar vazio.")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE session_id = ?",
                (novo_titulo, now, session_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
            contagem = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE session_id = ?", (session_id,)
            ).fetchone()
            row = conn.execute(
                "SELECT session_id, title, created_at, updated_at FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "session_id": row["session_id"],
            "title": row["title"] or "Conversa sem titulo",
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "message_count": int(contagem[0]) if contagem else 0,
        }

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT session_id, title, created_at, updated_at FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "session_id": row["session_id"],
            "title": row["title"] or "Conversa sem titulo",
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def delete_session(self, session_id: str) -> bool:
        """Remove a conversa e todo o dado vinculado. True se algo foi removido."""
        with self._connect() as conn:
            alvo = conn.execute(
                "SELECT 1 FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM feedback WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM module_progress WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            conn.commit()
        return alvo is not None

    def save_feedback(self, session_id: str, message_id: Optional[int], rating: str, comment: Optional[str] = None) -> int:
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO feedback (session_id, message_id, rating, comment, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, message_id, rating, comment, created_at),
            )
            if message_id is not None:
                conn.execute("UPDATE messages SET feedback = ? WHERE id = ? AND session_id = ?", (rating, message_id, session_id))
            conn.commit()
            return int(cur.lastrowid)

    def update_message_feedback(self, message_id: int, rating: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE messages SET feedback = ? WHERE id = ?", (rating, message_id))
            conn.commit()

    def get_last_message_id(self, session_id: str) -> Optional[int]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT 1",
                (session_id,),
            ).fetchone()
        return int(row["id"]) if row else None

    def record_quiz_attempt(
        self, session_id: str, module_id: str, correct: bool
    ) -> Dict[str, Any]:
        """Registra uma resposta de micro-quiz e retorna o progresso atualizado.

        O modulo e considerado concluido quando ha ao menos um acerto.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT attempts, correct_answers FROM module_progress
                WHERE session_id = ? AND module_id = ?
                """,
                (session_id, module_id),
            ).fetchone()
            attempts = (int(row["attempts"]) if row else 0) + 1
            correct_answers = (int(row["correct_answers"]) if row else 0) + (1 if correct else 0)
            completed = 1 if correct_answers > 0 else 0
            conn.execute(
                """
                INSERT INTO module_progress (session_id, module_id, attempts, correct_answers, completed, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id, module_id) DO UPDATE SET
                    attempts = excluded.attempts,
                    correct_answers = excluded.correct_answers,
                    completed = excluded.completed,
                    updated_at = excluded.updated_at
                """,
                (session_id, module_id, attempts, correct_answers, completed, now),
            )
            conn.commit()

        return {
            "session_id": session_id,
            "module_id": module_id,
            "attempts": attempts,
            "correct_answers": correct_answers,
            "completed": bool(completed),
            "updated_at": now,
        }

    def get_progress(self, session_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id, module_id, attempts, correct_answers, completed, updated_at
                FROM module_progress
                WHERE session_id = ?
                ORDER BY module_id ASC
                """,
                (session_id,),
            ).fetchall()
        return [
            {
                "session_id": row["session_id"],
                "module_id": row["module_id"],
                "attempts": int(row["attempts"]),
                "correct_answers": int(row["correct_answers"]),
                "completed": bool(row["completed"]),
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    @staticmethod
    def _survey_session_ref(session_id: Optional[str]) -> Optional[str]:
        """Gera referencia opaca da sessao (hash) para deduplicacao sem armazenar o ID real."""
        if not session_id:
            return None
        digest = hashlib.sha256(str(session_id).encode("utf-8")).hexdigest()
        return digest[:24]

    def survey_already_answered(self, session_ref: Optional[str], survey_type: str, module_id: Optional[str] = None) -> bool:
        if not session_ref:
            return False
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM survey_responses
                WHERE session_ref = ? AND survey_type = ? AND COALESCE(module_id, '') = COALESCE(?, '')
                LIMIT 1
                """,
                (session_ref, survey_type, module_id),
            ).fetchone()
        return row is not None

    def save_survey_response(
        self,
        *,
        survey_type: str,
        module_id: Optional[str],
        consent_accepted: bool,
        clarity_score: int,
        usability_score: int,
        trust_score: int,
        sus_score: Optional[float] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        created_at = datetime.now(timezone.utc).isoformat()
        session_ref = self._survey_session_ref(session_id)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO survey_responses
                    (created_at, survey_type, module_id, consent_accepted, clarity_score, usability_score, trust_score, sus_score, session_ref)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    survey_type,
                    module_id,
                    1 if consent_accepted else 0,
                    int(clarity_score),
                    int(usability_score),
                    int(trust_score),
                    sus_score,
                    session_ref,
                ),
            )
            conn.commit()
            return {"id": int(cur.lastrowid), "created_at": created_at, "survey_type": survey_type}
