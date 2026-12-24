import json
import os
import uuid
from pathlib import Path
from typing import Optional

import requests as http_requests
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from src.application.dtos import (
    ChatRequest,
    ChatResponse,
    FeedbackRequest,
    FeedbackResponse,
    ProgressResponse,
    QuizAnswerRequest,
    QuizAnswerResponse,
    QuizGenerateRequest,
    QuizGenerateResponse,
    SessionHistoryResponse,
    SessionListResponse,
    SessionRenameRequest,
    SessionSummary,
)
from src.application.use_cases import ChatTutorUseCase, ChatTutorStreamUseCase
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository
from src.infrastructure.quiz_service import TutorQuizService
from src.infrastructure.rag_service import TutorRAGService
from src.presentation.auth import create_session_token, get_optional_session_token

app = FastAPI(
    title="API Tutor IA - Criptomoedas e Tecnologia Blockchain",
    description="API do agente educacional para apoiar o ensino de Criptomoedas e Tecnologia Blockchain.",
    version="2.0.0",
)

rag_service_instance = TutorRAGService()
history_repository = SQLiteChatHistoryRepository()
quiz_service_instance = TutorQuizService(rag_service=rag_service_instance)


def get_chat_use_case():
    return ChatTutorUseCase(rag_service=rag_service_instance, history_repository=history_repository)


def get_chat_stream_use_case():
    return ChatTutorStreamUseCase(rag_service=rag_service_instance, history_repository=history_repository)


def get_quiz_service():
    return quiz_service_instance


class AuthTokenRequest(BaseModel):
    session_id: Optional[str] = None


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat_com_tutor(
    request: ChatRequest,
    use_case: ChatTutorUseCase = Depends(get_chat_use_case),
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    try:
        resultado = use_case.executar(request)
        return resultado
    except HTTPException:
        raise
    except Exception as e:
        message = str(e)
        lower = message.lower()
        if "connect" in lower or "connection" in lower or "timeout" in lower or "ollama" in lower:
            raise HTTPException(
                status_code=503,
                detail="Servico de IA indisponivel no momento. Verifique se o Ollama esta em execucao e tente novamente.",
            )
        raise HTTPException(status_code=500, detail=f"Erro interno ao processar a solicitacao: {message}")


@app.post("/api/v1/chat/stream")
async def chat_stream_com_tutor(
    request: ChatRequest,
    use_case: ChatTutorStreamUseCase = Depends(get_chat_stream_use_case),
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    """Endpoint de chat em streaming (Server-Sent Events).

    Formato de cada evento: data: {"type": "meta"|"token"|"done"|"error", ...}
    """

    def event_generator():
        try:
            for event in use_case.executar_stream(request):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            erro = {"type": "error", "message": str(exc)}
            yield f"data: {json.dumps(erro, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/sessions", response_model=SessionListResponse)
def list_sessions(
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    return {"sessions": history_repository.list_sessions()}


@app.get("/api/v1/sessions/{session_id}/messages", response_model=SessionHistoryResponse)
def get_session_messages(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    messages = history_repository.get_messages(session_id)
    return {"session_id": session_id, "messages": messages}


@app.patch("/api/v1/sessions/{session_id}", response_model=SessionSummary)
def rename_session(
    session_id: str,
    request: SessionRenameRequest,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    atualizada = history_repository.rename_session(session_id, request.title)
    if atualizada is None:
        raise HTTPException(status_code=404, detail="Conversa nao encontrada.")
    return atualizada


@app.get("/api/v1/sessions/{session_id}/export")
def export_session_markdown(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    """Exporta a conversa inteira em Markdown (arquivo .md para download)."""
    sessao = history_repository.get_session(session_id)
    titulo = sessao["title"] if sessao else "Conversa"
    messages = history_repository.get_messages(session_id)

    linhas = [f"# {titulo}", ""]
    if not messages:
        linhas.append("_Conversa sem mensagens._")
    for idx, item in enumerate(messages, start=1):
        linhas += [
            f"## {idx}. {item.get('pergunta', '')}",
            "",
            item.get("resposta", ""),
            "",
        ]
        fontes = item.get("sources") or []
        if fontes:
            linhas.append("Fontes:")
            for fonte in fontes:
                nome = fonte.get("file", "Documento")
                pagina = fonte.get("page")
                trecho = fonte.get("excerpt")
                detalhe = f" (pagina {pagina})" if pagina is not None else ""
                linhas.append(f"- {nome}{detalhe}")
                if trecho:
                    linhas.append(f"  > {trecho}")
            linhas.append("")

    conteudo = "\n".join(linhas).strip() + "\n"
    nome_arquivo = "conversa.md"
    if sessao:
        base = "".join(
            ch if ch.isalnum() else "-" for ch in sessao["title"].lower()
        ).strip("-")[:40]
        if base:
            nome_arquivo = f"{base}.md"
    return Response(
        content=conteudo,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


@app.delete("/api/v1/sessions/{session_id}")
def delete_session(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    removida = history_repository.delete_session(session_id)
    if not removida:
        history_repository.clear_session(session_id)
    return {"status": "ok", "session_id": session_id, "mensagem": "Conversa removida com sucesso."}


@app.post("/api/v1/feedback", response_model=FeedbackResponse)
def post_feedback(
    request: FeedbackRequest,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    message_id = request.message_id
    if message_id is None:
        message_id = history_repository.get_last_message_id(request.session_id)
    feedback_id = history_repository.save_feedback(
        session_id=request.session_id,
        message_id=message_id,
        rating=request.rating,
        comment=request.comment,
    )
    return {"status": "ok", "feedback_id": feedback_id}


@app.post("/api/v1/quiz/generate", response_model=QuizGenerateResponse)
def gerar_quiz(
    request: QuizGenerateRequest,
    quiz_service: TutorQuizService = Depends(get_quiz_service),
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    try:
        return quiz_service.gerar_quiz(request.module_id, request.level)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao gerar a pergunta do quiz: {exc}",
        )


@app.post("/api/v1/quiz/answer", response_model=QuizAnswerResponse)
def responder_quiz(
    request: QuizAnswerRequest,
    quiz_service: TutorQuizService = Depends(get_quiz_service),
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    try:
        resultado = quiz_service.responder_quiz(request.quiz_id, request.selected_option)
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Pergunta nao encontrada. Gere uma nova pergunta antes de responder.",
        )

    progress = history_repository.record_quiz_attempt(
        session_id=request.session_id,
        module_id=request.module_id,
        correct=resultado["correct"],
    )
    return {**resultado, "progress": progress}


@app.get("/api/v1/progress/{session_id}", response_model=ProgressResponse)
def obter_progresso(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    modules = history_repository.get_progress(session_id)
    return {"session_id": session_id, "modules": modules}


@app.post("/api/v1/auth/token")
def create_token(payload: AuthTokenRequest):
    session_id = payload.session_id or str(uuid.uuid4())
    token = create_session_token(session_id=session_id)
    return {"session_id": session_id, "access_token": token, "token_type": "bearer"}


@app.get("/health")
def health_check():
    chroma_path = Path(os.getenv("CHROMA_PATH", "crypto_db"))
    chroma_exists = chroma_path.exists()
    chroma_files = []
    if chroma_exists:
        try:
            chroma_files = [p.name for p in chroma_path.iterdir() if p.is_file()]
        except Exception:
            chroma_files = []

    # Contagem simples de documentos no diretorio de dados
    data_path = Path("data")
    pdf_count = len(list(data_path.rglob("*.pdf"))) if data_path.exists() else 0

    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    ollama_ok = False
    ollama_detail = "Nao verificado"
    try:
        resp = http_requests.get(f"{ollama_url}/api/tags", timeout=2)
        ollama_ok = resp.status_code == 200
        ollama_detail = "Conectado" if ollama_ok else f"Resposta HTTP {resp.status_code}"
    except Exception as exc:
        ollama_ok = False
        ollama_detail = f"Indisponivel: {exc.__class__.__name__}"

    status = "ok" if chroma_exists else "degraded"
    return {
        "status": status,
        "mensagem": "API do Tutor IA esta online.",
        "api": "online",
        "chroma": {
            "exists": chroma_exists,
            "path": str(chroma_path),
            "files": len(chroma_files),
        },
        "documents": {
            "pdf_count": pdf_count,
        },
        "ollama": {
            "connected": ollama_ok,
            "base_url": ollama_url,
            "detail": ollama_detail,
        },
    }
