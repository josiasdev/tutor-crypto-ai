import csv
import io
import json
import os
import uuid
from pathlib import Path
from typing import Optional

import requests as http_requests
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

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
    SurveyRequest,
    SurveyResponse,
)
from src.application.use_cases import ChatTutorUseCase, ChatTutorStreamUseCase
from src.infrastructure.persistence.session_repository import SQLiteChatHistoryRepository
from src.infrastructure.quiz_service import TutorQuizService
from src.infrastructure.rag_service import TutorRAGService
from src.presentation.auth import create_session_token, get_optional_session_token, require_admin_token

TAGS_METADATA = [
    {
        "name": "Chat",
        "description": "Conversa com o tutor no modo explicativo ou socrático, inclusive em streaming (Server-Sent Events).",
    },
    {
        "name": "Sessões",
        "description": "Histórico de conversas: listagem, mensagens, renomeação, exportação em Markdown e exclusão.",
    },
    {
        "name": "Feedback",
        "description": "Avaliação das respostas do tutor pelo usuário (util ou nao_util).",
    },
    {
        "name": "Quiz",
        "description": "Geração e correção das perguntas de quiz dos módulos da trilha de aprendizagem.",
    },
    {
        "name": "Progresso",
        "description": "Progresso da sessão nos módulos da trilha de aprendizagem.",
    },
    {
        "name": "Avaliação",
        "description": "Questionário pós-uso anônimo (Likert) para avaliação do tutor, com consentimento LGPD.",
    },
    {
        "name": "Administração",
        "description": "Painel restrito por ADMIN_TOKEN com lacunas do acervo e métricas anonimizadas.",
    },
    {
        "name": "Autenticação",
        "description": "Emissão de token de sessão para uso no cabeçalho Authorization.",
    },
    {
        "name": "Sistema",
        "description": "Verificação de saúde da API, do banco de dados vetorial e do serviço de IA (Ollama).",
    },
]

DESCRIPTION_API = """
API educacional que ensina **Criptomoedas e Tecnologia Blockchain** por meio de um tutor
conversacional com busca vetorial (RAG), trilha de aprendizagem, quizzes e exportação do histórico.

## O que você pode fazer

- Conversar com o tutor nos modos **Explicativo** e **Socrático**, nos níveis **Iniciante** e **Avançado**
- Receber as respostas em streaming (Server-Sent Events) em `/api/v1/chat/stream`
- Listar, renomear, exportar em Markdown e remover conversas salvas
- Gerar e responder perguntas de quiz por módulo, acompanhando o progresso
- Avaliar as respostas do tutor com feedback
- Consultar a saúde da API, do banco vetorial e do Ollama

## Autorização

Os endpoints de chat, sessões, quiz, progresso e feedback aceitam o cabeçalho
`Authorization: Bearer <token>`. O token é obtido em `/api/v1/auth/token`; quando o
cabeçalho não é enviado, a API cria um novo identificador de sessão automaticamente.
Um token inválido ou expirado resulta no erro `401` (não autorizado).

## Links

- [GitHub](https://github.com/josiasdev)
- [Portfólio](https://josias-batista-portfolio.vercel.app)
- [LinkedIn](https://www.linkedin.com/in/josias-batista/)
""".strip()

app = FastAPI(
    title="API Tutor IA - Criptomoedas e Tecnologia Blockchain",
    summary="Tutor IA de Criptomoedas e Tecnologia Blockchain",
    description=DESCRIPTION_API,
    version="2.0.0",
    openapi_tags=TAGS_METADATA,
    terms_of_service="https://josias-batista-portfolio.vercel.app",
    contact={
        "name": "Josias Batista",
        "url": "https://www.linkedin.com/in/josias-batista/",
    },
    license_info={
        "name": "MIT",
        "url": "https://github.com/josiasdev/tutor-crypto-ai/blob/main/LICENSE",
    },
    openapi_external_docs={
        "description": "Repositório do projeto no GitHub",
        "url": "https://github.com/josiasdev/tutor-crypto-ai",
    },
    docs_url=None,
)

DOCS_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link type="text/css" rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<link rel="shortcut icon" href="https://fastapi.tiangolo.com/img/favicon.png">
<title>API Tutor IA - Documentação (Swagger UI)</title>
<style>
    body { margin: 0; background: #f8fafc; }
    .topo {
        display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: center;
        justify-content: space-between; padding: 14px 24px;
        background: #0f172a; color: #f8fafc;
        font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    }
    .topo h1 { margin: 0; font-size: 16px; font-weight: 600; }
    .topo nav { display: flex; gap: 16px; }
    .topo a { color: #93c5fd; font-size: 14px; text-decoration: none; }
    .topo a:hover { text-decoration: underline; }
    .conteudo { max-width: 1440px; margin: 0 auto; }
    .required::after { content: "obrigatório" !important; }
</style>
</head>
<body>
<header class="topo">
    <h1>API Tutor IA - Criptomoedas e Tecnologia Blockchain</h1>
    <nav aria-label="Links do autor">
        <a href="https://github.com/josiasdev" target="_blank" rel="noopener noreferrer">GitHub</a>
        <a href="https://josias-batista-portfolio.vercel.app" target="_blank" rel="noopener noreferrer">Portfólio</a>
        <a href="https://www.linkedin.com/in/josias-batista/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
    </nav>
</header>
<main class="conteudo">
    <div id="swagger-ui"></div>
</main>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
const ui = SwaggerUIBundle({
    url: "/openapi.json",
    dom_id: "#swagger-ui",
    deepLinking: true,
    persistAuthorization: true,
    layout: "BaseLayout",
    presets: [
        SwaggerUIBundle.presets.apis,
        SwaggerUIBundle.SwaggerUIStandalonePreset
    ]
});
window.ui = ui;

// Rótulos do Swagger UI traduzidos para português do Brasil.
const TRADUCOES = {
    "Try it out": "Testar agora",
    "Try it out!": "Testar agora",
    "Execute": "Executar",
    "Cancel": "Cancelar",
    "Clear": "Limpar",
    "Close": "Fechar",
    "Expand all": "Expandir tudo",
    "Collapse all": "Recolher tudo",
    "Expand operation": "Expandir operação",
    "Collapse operation": "Recolher operação",
    "Base URL": "URL base",
    "Server URL": "URL do servidor",
    "Servers": "Servidores",
    "Server": "Servidor",
    "Authorize": "Autorizar",
    "Available authorizations": "Autorizações disponíveis",
    "Logout": "Encerrar sessão",
    "Schema": "Esquema",
    "Example Value": "Valor de exemplo",
    "Model": "Modelo",
    "Description": "Descrição",
    "Parameters": "Parâmetros",
    "Parameter": "Parâmetro",
    "Request body": "Corpo da requisição",
    "Responses": "Respostas",
    "Response headers": "Cabeçalhos da resposta",
    "Successful Response": "Resposta de sucesso",
    "Default Response": "Resposta padrão",
    "No operations defined in spec!": "Nenhuma operação definida na especificação!",
    "No matching operations found": "Nenhuma operação encontrada",
    "Download the OpenAPI specification": "Baixar a especificação OpenAPI",
    "Copy": "Copiar",
    "Copied": "Copiado",
    "Username": "Usuário",
    "Password": "Senha",
    "Client ID": "ID do cliente",
    "Client secret": "Segredo do cliente",
    "Error!": "Erro!",
    "Show": "Mostrar",
    "Hide": "Ocultar",
    "Name": "Nome",
    "Type": "Tipo",
    "Field": "Campo",
    "Required": "Obrigatório",
    "required": "obrigatório",
    "deprecated": "obsoleto",
    "Deprecated": "Obsoleto",
    "Terms of service": "Termos de serviço",
    "Josias Batista - Website": "Josias Batista - Site",
    "- Website": "- Site",
    "Website": "Site",
    "Code": "Código",
    "Media type": "Tipo de mídia",
    "Media Type": "Tipo de mídia",
    "Controls": "Controles",
    "Validation Error": "Erro de validação",
    "No links": "Nenhum link",
    "Edit Value": "Editar valor",
    "Copy path to clipboard": "Copiar caminho para a área de transferência",
    "Request content type": "Tipo de conteúdo da requisição",
    "(header)": "(cabeçalho)",
    "(path)": "(caminho)",
    "(query)": "(consulta)",
    "header": "cabeçalho",
    "path": "caminho",
    "query": "consulta",
    "Loading": "Carregando"
};

function traduzirTexto(texto) {
    const m = texto.match(/^(\\s*)([\\s\\S]*?)(\\s*)$/);
    if (!m) return texto;
    const alvo = TRADUCOES[m[2]];
    return alvo ? m[1] + alvo + m[3] : texto;
}

function traduzirNos(raiz) {
    const walker = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    const nos = [];
    while (walker.nextNode()) nos.push(walker.currentNode);
    for (const no of nos) {
        const novo = traduzirTexto(no.nodeValue);
        if (novo !== no.nodeValue) no.nodeValue = novo;
    }
    const elementos = raiz.querySelectorAll ? raiz.querySelectorAll("*") : [];
    for (const el of elementos) {
        for (const attr of ["title", "placeholder", "aria-label"]) {
            const valor = el.getAttribute(attr);
            if (valor && TRADUCOES[valor.trim()]) {
                el.setAttribute(attr, TRADUCOES[valor.trim()]);
            }
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    traduzirNos(document.body);
    const observador = new MutationObserver(() => traduzirNos(document.body));
    observador.observe(document.body, { childList: true, subtree: true, characterData: true });
});
</script>
</body>
</html>
"""


@app.get("/", include_in_schema=False)
def raiz():
    """Redireciona a raiz da API para a documentação Swagger."""
    return RedirectResponse(url="/docs")


@app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
def documentacao_swagger_ui():
    """Página da documentação Swagger UI em português do Brasil."""
    return HTMLResponse(DOCS_HTML)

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
    """Requisição para emissão de token de sessão."""

    session_id: Optional[str] = Field(
        default=None,
        description="Identificador da sessão. Quando ausente, um novo identificador é gerado.",
    )


@app.post(
    "/api/v1/chat",
    response_model=ChatResponse,
    tags=["Chat"],
    summary="Conversar com o tutor",
    description="Envia uma pergunta do usuário e retorna a resposta completa do tutor, com o nível, o modo de estudo e as fontes utilizadas.",
    response_description="Resposta do tutor com as fontes utilizadas",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
        503: {"description": "Serviço de IA indisponível (Ollama fora do ar)"},
        500: {"description": "Erro interno ao processar a pergunta"},
    },
)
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


@app.post(
    "/api/v1/chat/stream",
    tags=["Chat"],
    summary="Conversar com o tutor em streaming",
    description=(
        "Envia a pergunta e recebe a resposta em streaming (Server-Sent Events). "
        "Cada evento tem o formato data: {\"type\": \"meta\" | \"token\" | \"done\" | \"error\", ...}, "
        "em que os eventos token carregam pedaços da resposta."
    ),
    response_description="Fluxo de eventos Server-Sent Events com a resposta do tutor",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
    },
)
async def chat_stream_com_tutor(
    request: ChatRequest,
    use_case: ChatTutorStreamUseCase = Depends(get_chat_stream_use_case),
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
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


@app.get(
    "/api/v1/sessions",
    response_model=SessionListResponse,
    tags=["Sessões"],
    summary="Listar conversas salvas",
    description="Retorna todas as conversas salvas, com título, número de mensagens e datas de criação e atualização.",
    response_description="Lista de conversas salvas",
    responses={401: {"description": "Cabeçalho Authorization com token inválido ou expirado"}},
)
def list_sessions(
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    return {"sessions": history_repository.list_sessions()}


@app.get(
    "/api/v1/sessions/{session_id}/messages",
    response_model=SessionHistoryResponse,
    tags=["Sessões"],
    summary="Obter mensagens de uma conversa",
    description="Retorna todas as mensagens da conversa: pergunta, resposta, nível, modo de estudo, feedback e fontes.",
    response_description="Mensagens da conversa (lista vazia quando a conversa não existe)",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
    },
)
def get_session_messages(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    messages = history_repository.get_messages(session_id)
    return {"session_id": session_id, "messages": messages}


@app.patch(
    "/api/v1/sessions/{session_id}",
    response_model=SessionSummary,
    tags=["Sessões"],
    summary="Renomear conversa",
    description="Atualiza o título de uma conversa existente (1 a 80 caracteres).",
    response_description="Conversa atualizada",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
        404: {"description": "Conversa não encontrada"},
    },
)
def rename_session(
    session_id: str,
    request: SessionRenameRequest,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    atualizada = history_repository.rename_session(session_id, request.title)
    if atualizada is None:
        raise HTTPException(status_code=404, detail="Conversa nao encontrada.")
    return atualizada


@app.get(
    "/api/v1/sessions/{session_id}/export",
    tags=["Sessões"],
    summary="Exportar conversa em Markdown",
    description="Gera um arquivo Markdown com a conversa inteira, as perguntas, as respostas e as fontes citadas, pronto para download.",
    response_description="Arquivo .md da conversa para download",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
    },
)
def export_session_markdown(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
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


@app.delete(
    "/api/v1/sessions/{session_id}",
    tags=["Sessões"],
    summary="Remover conversa",
    description="Remove a conversa e todo o seu histórico de mensagens.",
    response_description="Confirmação da remoção da conversa",
    responses={401: {"description": "Cabeçalho Authorization com token inválido ou expirado"}},
)
def delete_session(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    removida = history_repository.delete_session(session_id)
    if not removida:
        history_repository.clear_session(session_id)
    return {"status": "ok", "session_id": session_id, "mensagem": "Conversa removida com sucesso."}


@app.post(
    "/api/v1/feedback",
    response_model=FeedbackResponse,
    tags=["Feedback"],
    summary="Avaliar uma resposta do tutor",
    description="Registra se a resposta foi útil ou não útil, com comentário opcional. Quando message_id não é informado, a última mensagem da conversa é avaliada.",
    response_description="Identificador do registro de feedback",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
        422: {"description": "Avaliação inválida (rating deve ser util ou nao_util)"},
    },
)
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


@app.post(
    "/api/v1/survey",
    response_model=SurveyResponse,
    tags=["Avaliação"],
    summary="Registrar questionário pós-uso anônimo",
    description=(
        "Registra uma avaliação anônima (Likert 1 a 5) sobre a experiência com o tutor. "
        "Exige consentimento LGPD explícito e não coleta nome, e-mail ou comentário livre. "
        "Quando session_id é informado, apenas um hash opaco é usado para evitar duplicidade."
    ),
    response_description="Confirmação do registro da avaliação",
    responses={
        409: {"description": "Avaliação já registrada para esta sessão/módulo"},
        422: {"description": "Dados inválidos ou consentimento LGPD ausente"},
    },
)
def post_survey(request: SurveyRequest):
    session_ref = history_repository._survey_session_ref(request.session_id)
    if history_repository.survey_already_answered(session_ref, request.survey_type, request.module_id):
        return {"status": "already_answered", "survey_id": None, "message": "Avaliação já registrada para esta sessão/módulo."}
    saved = history_repository.save_survey_response(
        survey_type=request.survey_type,
        module_id=request.module_id,
        consent_accepted=request.consent_accepted,
        clarity_score=request.clarity_score,
        usability_score=request.usability_score,
        trust_score=request.trust_score,
        sus_score=request.sus_score,
        session_id=request.session_id,
    )
    return {"status": "ok", "survey_id": saved["id"], "message": "Avaliação registrada com sucesso. Obrigado!"}


@app.post(
    "/api/v1/quiz/generate",
    response_model=QuizGenerateResponse,
    tags=["Quiz"],
    summary="Gerar pergunta do quiz",
    description="Cria uma pergunta de múltipla escolha (alternativas A a D) para o módulo e o nível informados, com as fontes do material de estudo.",
    response_description="Pergunta do quiz com as alternativas e as fontes",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
        422: {"description": "Módulo ou nível inválidos"},
        502: {"description": "Falha ao gerar a pergunta com o serviço de IA"},
    },
)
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


@app.post(
    "/api/v1/quiz/answer",
    response_model=QuizAnswerResponse,
    tags=["Quiz"],
    summary="Responder pergunta do quiz",
    description="Valida a alternativa escolhida, registra a tentativa na sessão e devolve o progresso atualizado do módulo.",
    response_description="Resultado da resposta com o progresso do módulo",
    responses={
        401: {"description": "Cabeçalho Authorization com token inválido ou expirado"},
        404: {"description": "Pergunta não encontrada (gere uma nova antes de responder)"},
        422: {"description": "Alternativa inválida (deve ser A, B, C ou D)"},
    },
)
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


@app.get(
    "/api/v1/progress/{session_id}",
    response_model=ProgressResponse,
    tags=["Progresso"],
    summary="Consultar progresso nos módulos",
    description="Retorna tentativas, acertos e conclusão de cada módulo da trilha para a sessão informada.",
    response_description="Progresso da sessão por módulo",
    responses={401: {"description": "Cabeçalho Authorization com token inválido ou expirado"}},
)
def obter_progresso(
    session_id: str,
    _token_payload: Optional[dict] = Depends(get_optional_session_token),
):
    modules = history_repository.get_progress(session_id)
    return {"session_id": session_id, "modules": modules}


@app.post(
    "/api/v1/auth/token",
    tags=["Autenticação"],
    summary="Gerar token de sessão",
    description="Emite um token JWT de sessão para uso no cabeçalho Authorization. Quando session_id não é informado, um novo identificador é criado.",
    response_description="Token de sessão e identificador da sessão",
)
def create_token(payload: AuthTokenRequest):
    session_id = payload.session_id or str(uuid.uuid4())
    token = create_session_token(session_id=session_id)
    return {"session_id": session_id, "access_token": token, "token_type": "bearer"}


@app.get(
    "/health",
    tags=["Sistema"],
    summary="Verificar saúde da API",
    description="Informa se a API está online e o estado do banco vetorial, dos documentos PDF e da conexão com o Ollama.",
    response_description="Estado da API, do banco vetorial e do Ollama",
)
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


@app.get(
    "/api/v1/admin/gaps",
    tags=["Administração"],
    summary="Painel de lacunas do acervo",
    description="Retorna métricas anonimizadas: lacunas (grounded=False), feedback por nível, latência média e taxa de ancoragem. Requer ADMIN_TOKEN.",
    responses={401: {"description": "Token administrativo inválido"}, 503: {"description": "ADMIN_TOKEN não configurado"}},
)
def get_admin_gaps(limit: int = 20, _admin: str = Depends(require_admin_token)):
    return {
        "grounded_rate": history_repository.get_grounded_rate(),
        "feedback_by_level": history_repository.get_feedback_by_level(),
        "latency_summary": history_repository.get_latency_summary(),
        "gaps": history_repository.get_gap_report(limit=limit),
    }


@app.get(
    "/api/v1/admin/gaps/export",
    tags=["Administração"],
    summary="Exportar lacunas em CSV anonimizado",
    description="Exporta CSV anonimizado para análise no TCC (sem IDs de sessão ou dados pessoais). Requer ADMIN_TOKEN.",
    responses={401: {"description": "Token administrativo inválido"}, 503: {"description": "ADMIN_TOKEN não configurado"}},
)
def export_admin_gaps_csv(limit: int = 100, _admin: str = Depends(require_admin_token)):
    gaps = history_repository.get_gap_report(limit=limit)
    feedback = history_repository.get_feedback_by_level()
    latency = history_repository.get_latency_summary()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "secao", "pergunta", "nivel", "ocorrencias", "ultima_ocorrencia",
        "util", "nao_util", "sem_feedback", "total",
        "amostras", "ttft_medio_ms", "total_medio_ms",
    ])
    for g in gaps:
        writer.writerow(["gap_grounded_false", g.get("pergunta", ""), g.get("nivel", ""), g.get("ocorrencias", 0), g.get("ultima_ocorrencia", ""), "", "", "", "", "", "", ""])
    for f in feedback:
        writer.writerow(["feedback_por_nivel", "", f.get("nivel", ""), "", "", f.get("util", 0), f.get("nao_util", 0), f.get("sem_feedback", 0), f.get("total", 0), "", "", ""])
    for l in latency:
        writer.writerow(["latencia", "", l.get("nivel", ""), "", "", "", "", "", "", l.get("amostras", 0), l.get("ttft_medio_ms", ""), l.get("total_medio_ms", "")])
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="lacunas_acervo_anonimizado.csv"'},
    )
