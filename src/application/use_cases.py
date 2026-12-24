import time
import uuid
from typing import Optional, List, Dict, Any

from src.application.dtos import ChatRequest, ChatResponse
from src.infrastructure.rag_service import TutorRAGService


def _historico_recente(history_repository, session_id: str, limit: int = 4) -> List[Dict[str, str]]:
    """Retorna as ultimas trocas da sessao para a reescrita de consulta.

    Retorna lista vazia quando nao ha repositorio, mensagens ou leitura
    disponivel, de modo que a reescrita seja pulada sem erro.
    """
    if history_repository is None:
        return []
    getter = getattr(history_repository, "get_messages", None)
    if getter is None:
        return []
    try:
        messages = getter(session_id) or []
    except Exception:
        return []
    if not isinstance(messages, list):
        return []
    recent: List[Dict[str, str]] = []
    for item in messages[-limit:]:
        if not isinstance(item, dict):
            continue
        recent.append({
            "pergunta": str(item.get("pergunta", "")),
            "resposta": str(item.get("resposta", "")),
        })
    return recent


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
            history = _historico_recente(self.history_repository, session_id)
            result = gerar_rico(pergunta=request.pergunta, nivel=nivel, mode=mode, history=history)
        elif gerar_simples is not None:
            result = gerar_simples(pergunta=request.pergunta, nivel=nivel)
        else:
            result = "Servico de IA indisponivel no momento."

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
                self.history_repository.save_message(
                    session_id=session_id,
                    pergunta=request.pergunta,
                    resposta=answer,
                    nivel=nivel,
                    mode=mode,
                    grounded=grounded,
                    sources=sources,
                )
            except Exception:
                # Persistencia de historico nao deve impedir a resposta ao usuario.
                pass

        return response


class ChatTutorStreamUseCase:
    """Caso de uso de chat com resposta em streaming (eventos meta/token/done)."""

    def __init__(self, rag_service, history_repository=None):
        self.rag_service = rag_service
        self.history_repository = history_repository

    def executar_stream(self, request: ChatRequest):
        """Gera os eventos SSE da conversa e persiste a resposta ao final.

        Ordem dos eventos: meta, um ou mais token e done (com message_id).
        Em caso de falha no meio do stream, emite um evento `error`.
        """
        session_id = request.session_id or str(uuid.uuid4())
        answer_parts: List[str] = []
        meta: Dict[str, Any] = {
            "grounded": False,
            "sources": [],
            "rewritten_query": request.pergunta,
        }

        stream_fn = getattr(self.rag_service, "stream_answer", None)
        if stream_fn is None:
            yield {"type": "error", "message": "Servico de IA sem suporte a streaming."}
            return

        history = _historico_recente(self.history_repository, session_id)
        started_at = time.perf_counter()
        ttft_ms: Optional[float] = None
        try:
            for event in stream_fn(
                pergunta=request.pergunta,
                nivel=request.nivel,
                mode=request.mode,
                history=history,
            ):
                etype = event.get("type")
                if etype == "meta":
                    meta = event
                    yield {
                        "type": "meta",
                        "grounded": bool(event.get("grounded", False)),
                        "sources": event.get("sources", []),
                        "rewritten_query": event.get("rewritten_query", request.pergunta),
                        "session_id": session_id,
                    }
                elif etype == "token":
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - started_at) * 1000
                    content = event.get("content", "")
                    answer_parts.append(content)
                    yield {"type": "token", "content": content}
        except Exception as exc:
            yield {"type": "error", "message": str(exc)}
            return

        total_ms = (time.perf_counter() - started_at) * 1000
        answer = "".join(answer_parts)
        message_id = None
        if self.history_repository is not None:
            try:
                message_id = self.history_repository.save_message(
                    session_id=session_id,
                    pergunta=request.pergunta,
                    resposta=answer,
                    nivel=request.nivel,
                    mode=request.mode,
                    grounded=bool(meta.get("grounded", False)),
                    sources=meta.get("sources", []),
                    ttft_ms=ttft_ms,
                    total_ms=total_ms,
                )
            except Exception:
                # Persistencia de historico nao deve impedir o stream.
                message_id = None
        yield {"type": "done", "message_id": message_id}
