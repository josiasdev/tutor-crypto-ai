from typing import Protocol, List, Dict, Any, Optional


class ChatHistoryRepositoryPort(Protocol):
    def save_message(self, session_id: str, pergunta: str, resposta: str, nivel: str, mode: str, grounded: bool, sources: List[Dict[str, Any]]) -> int:
        ...

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        ...

    def clear_session(self, session_id: str) -> None:
        ...

    def save_feedback(self, session_id: str, message_id: Optional[int], rating: str, comment: Optional[str] = None) -> int:
        ...

    def update_message_feedback(self, message_id: int, rating: str) -> None:
        ...
