import uuid
from typing import Optional

from src.application.dtos import ChatRequest, ChatResponse
from src.infrastructure.rag_service import TutorRAGService


class ChatTutorUseCase:
    def __init__(self, rag_service: TutorRAGService, history_repository=None):
        self.rag_service = rag_service
        self.history_repository = history_repository

    def executar(self, request: ChatRequest) -> ChatResponse:
        session_id = request.session_id or str(uuid.uuid4())
        nivel = request.nivel
        mode = request.mode

        # Compatibilidade: prefere metodo rico quando implementado pela classe real.
        gerar_rico = getattr(self.rag_service, "gerar_resposta_com_fontes", None)
        gerar_simples = getattr(self.rag_service, "gerar_resposta", None)
        if gerar_rico is not None and getattr(self.rag_service.__class__, "gerar_resposta_com_fontes", None) is not None:
            result = gerar_rico(pergunta=request.pergunta, nivel=nivel, mode=mode)
        else:
            result = gerar_simples(pergunta=request.pergunta, nivel=nivel)

        if isinstance(result, str):
            answer = result
            grounded = False
            sources = []
        else:
            answer = result.get("answer", "")
            grounded = bool(result.get("grounded", False))
            sources = result.get("sources", [])

        response = ChatResponse(
            resposta=answer,
            answer=answer,
            level=nivel,
            mode=mode,
            grounded=grounded,
            sources=sources,
            session_id=session_id,
        )

        if self.history_repository is not None:
            try:
                message_id = self.history_repository.save_message(
                    session_id=session_id,
                    pergunta=request.pergunta,
                    resposta=answer,
                    nivel=nivel,
                    mode=mode,
                    grounded=grounded,
                    sources=sources,
                )
                # message_id is stored; not exposed in response to keep contract simple
            except Exception:
                # Persistencia de historico nao deve impedir a resposta ao usuario.
                pass

        return response
