import json
import uuid

import requests
import streamlit as st

from src.presentation.styles import get_styles
from src.presentation.components import (
    render_continuation_options,
    render_about_page,
    render_learning_path_page,
)

st.set_page_config(
    page_title="Tutor IA - Criptomoedas e Tecnologia Blockchain",
    page_icon=":material/school:",
    layout="centered",
    initial_sidebar_state="expanded",
)

API_BASE_URL = "http://localhost:8000"
API_CHAT_URL = f"{API_BASE_URL}/api/v1/chat"
API_CHAT_STREAM_URL = f"{API_BASE_URL}/api/v1/chat/stream"
API_HEALTH_URL = f"{API_BASE_URL}/health"
API_FEEDBACK_URL = f"{API_BASE_URL}/api/v1/feedback"
API_SURVEY_URL = f"{API_BASE_URL}/api/v1/survey"

APP_TITLE = "Tutor IA: Criptomoedas e Tecnologia Blockchain"
APP_SUBTITLE = "Qual conceito de criptomoedas ou blockchain você quer desmistificar hoje?"

SUGGESTION_CARDS = [
    ("Blockchain", "O que é um contrato inteligente e por que ele é imutável?"),
    ("Consenso", "Qual a diferença entre Proof of Work e Proof of Stake?"),
    ("Criptomoedas", "Para que servem a chave pública e a chave privada em uma carteira?"),
    ("Contabilização", "Como o modelo UTXO do Bitcoin difere do modelo de contas do Ethereum?"),
]


def _get_session_id() -> str:
    qp = st.query_params.get("session_id")
    if isinstance(qp, list):
        qp = qp[0] if qp else None
    if qp:
        return str(qp)
    return ""


def _ensure_session_id() -> str:
    if "session_id" not in st.session_state or not st.session_state.session_id:
        existing = _get_session_id()
        st.session_state.session_id = existing or str(uuid.uuid4())
        st.query_params["session_id"] = st.session_state.session_id
    return st.session_state.session_id


def _api_get(url: str, timeout: float = 3.0):
    try:
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200:
            return resp.json()
    except requests.exceptions.RequestException:
        return None
    return None


def _load_module_progress(session_id: str) -> dict:
    """Carrega o progresso dos micro-quizzes por modulo da sessao."""
    data = _api_get(f"{API_BASE_URL}/api/v1/progress/{session_id}", timeout=4.0)
    if not data:
        return {}
    return {
        item.get("module_id"): item
        for item in data.get("modules", [])
        if item.get("module_id")
    }


def _load_history_from_backend(session_id: str):
    data = _api_get(f"{API_BASE_URL}/api/v1/sessions/{session_id}/messages", timeout=4.0)
    if not data:
        return []
    messages = []
    for item in data.get("messages", []):
        messages.append({"role": "user", "content": item.get("pergunta", "")})
        messages.append({
            "role": "assistant",
            "content": item.get("resposta", ""),
            "grounded": item.get("grounded", False),
            "sources": item.get("sources", []),
            "feedback": item.get("feedback"),
            "message_id": item.get("id"),
        })
    return messages


def _post_feedback(session_id: str, message_id, rating: str):
    try:
        requests.post(
            API_FEEDBACK_URL,
            json={"session_id": session_id, "message_id": message_id, "rating": rating},
            timeout=5,
        )
        return True
    except requests.exceptions.RequestException:
        return False


def _post_survey(payload: dict):
    try:
        resp = requests.post(API_SURVEY_URL, json=payload, timeout=5)
        if resp.status_code == 200:
            return resp.json()
        return {"status": "error", "message": f"Erro ao registrar avaliação ({resp.status_code})."}
    except requests.exceptions.RequestException:
        return {"status": "error", "message": "Não foi possível conectar à API para registrar a avaliação."}


def _clear_backend_session(session_id: str):
    try:
        requests.delete(f"{API_BASE_URL}/api/v1/sessions/{session_id}", timeout=4)
    except requests.exceptions.RequestException:
        pass


def _load_sessions() -> list:
    """Lista as conversas salvas no backend (mais recentes primeiro)."""
    data = _api_get(f"{API_BASE_URL}/api/v1/sessions", timeout=4.0)
    if not data:
        return []
    return data.get("sessions", []) or []


def _rename_backend_session(session_id: str, titulo: str) -> bool:
    try:
        resp = requests.patch(
            f"{API_BASE_URL}/api/v1/sessions/{session_id}",
            json={"title": titulo},
            timeout=5,
        )
        return resp.status_code == 200
    except requests.exceptions.RequestException:
        return False


def _export_backend_markdown(session_id: str) -> str:
    try:
        resp = requests.get(
            f"{API_BASE_URL}/api/v1/sessions/{session_id}/export", timeout=8
        )
        if resp.status_code == 200:
            return resp.text
    except requests.exceptions.RequestException:
        pass
    return ""


def _open_conversation(novo_id: str):
    """Troca a conversa ativa e carrega o historico dela."""
    if not novo_id or novo_id == st.session_state.get("session_id"):
        return
    st.session_state.session_id = novo_id
    st.query_params["session_id"] = novo_id
    st.session_state.messages = _load_history_from_backend(novo_id)
    st.session_state.history_loaded = True
    st.session_state.pending_prompt = None


def _rename_conversation(session_id: str):
    titulo = st.session_state.get(f"rename_input_{session_id}", "")
    if titulo:
        _rename_backend_session(session_id, titulo)


def _delete_conversation(session_id: str):
    """Exclui a conversa; se for a ativa, abre uma nova."""
    _clear_backend_session(session_id)
    if session_id == st.session_state.get("session_id"):
        st.session_state.session_id = str(uuid.uuid4())
        st.query_params["session_id"] = st.session_state.session_id
        st.session_state.messages = []
        st.session_state.history_loaded = True
        st.session_state.pending_prompt = None


def _stream_from_api(payload: dict, holder: dict):
    """Consome o endpoint SSE e rende os tokens para st.write_stream.

    Guarda em `holder` os eventos auxiliares (meta, done e error) para uso
    posterior pelo fluxo principal.
    """
    try:
        with requests.post(API_CHAT_STREAM_URL, json=payload, stream=True, timeout=120) as resp:
            if resp.status_code != 200:
                detail = resp.text
                try:
                    detail = resp.json().get("detail", detail)
                except Exception:
                    pass
                holder["error"] = f"Erro na API ({resp.status_code}): {detail}"
                return

            for raw_line in resp.iter_lines(decode_unicode=True):
                if not raw_line or not raw_line.startswith("data:"):
                    continue
                try:
                    event = json.loads(raw_line[5:].strip())
                except ValueError:
                    continue
                etype = event.get("type")
                if etype == "meta":
                    holder["meta"] = event
                elif etype == "token":
                    yield event.get("content", "")
                elif etype == "done":
                    holder["message_id"] = event.get("message_id")
                elif etype == "error":
                    holder["error"] = event.get("message", "Erro desconhecido no stream.")
    except requests.exceptions.RequestException:
        holder["error"] = (
            "Serviço indisponível no momento. Verifique se a API FastAPI está em execução na porta 8000."
        )
    except Exception as exc:
        # Qualquer falha inesperada (decode, parsing, runtime) fica visível
        # para o usuário em vez de cair na mensagem genérica do chamador.
        holder["error"] = f"Falha ao receber a resposta em streaming ({type(exc).__name__}): {exc}"


def submit_prompt(prompt_text: str):
    st.session_state.pending_prompt = prompt_text
    st.rerun()


def start_module_study(prompt_text: str):
    """Leva automaticamente para a aba Tutor com a pergunta do módulo pronta."""
    st.session_state.pending_prompt = prompt_text
    st.session_state["nav_view"] = "Tutor"
    st.rerun()


def _sync_nivel_lateral():
    """Sincrona o nivel escolhido na barra lateral para o seletor principal."""
    st.session_state.nivel_principal = st.session_state.nivel_lateral


def _sync_nivel_principal():
    """Sincrona o nivel escolhido no seletor principal para a barra lateral."""
    st.session_state.nivel_lateral = st.session_state.nivel_principal


# --- ESTADO DA SESSAO ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None
if "history_loaded" not in st.session_state:
    st.session_state.history_loaded = False
if "nivel_lateral" not in st.session_state:
    st.session_state.nivel_lateral = "Iniciante"
if "nivel_principal" not in st.session_state:
    st.session_state.nivel_principal = "Iniciante"
if "modo_escuro" not in st.session_state:
    st.session_state.modo_escuro = True

session_id = _ensure_session_id()

if not st.session_state.history_loaded:
    loaded = _load_history_from_backend(session_id)
    if loaded:
        st.session_state.messages = loaded
    st.session_state.history_loaded = True

# --- AREA PRINCIPAL ---
def _survey_key(survey_type: str, module_id: str | None, session_id: str) -> str:
    return f"{survey_type}:{module_id or 'session'}:{session_id}"


def render_survey_panel(survey_type: str, session_id: str, module_id: str | None = None, title: str = "Avaliar experiência"):
    """Formulário Likert anônimo com consentimento LGPD (sem PII)."""
    key_base = _survey_key(survey_type, module_id, session_id)
    answered_key = f"survey_answered_{key_base}"
    if st.session_state.get(answered_key):
        st.success("Avaliação registrada. Obrigado!")
        return
    with st.expander(title, expanded=False):
        st.caption(
            "Termo de consentimento (LGPD): participação voluntária e anônima. "
            "Não coletamos nome, e-mail nem comentários livres. As respostas (notas de 1 a 5) "
            "serão usadas apenas para avaliação acadêmica do tutor no TCC. Você pode fechar sem responder."
        )
        consent = st.checkbox("Li e aceito participar da avaliação anônima.", key=f"consent_{key_base}")
        st.markdown("**1.** As respostas do tutor foram claras.")
        clarity = st.radio("Clareza", [1, 2, 3, 4, 5], horizontal=True, index=2, key=f"clarity_{key_base}", label_visibility="collapsed")
        st.markdown("**2.** O tutor foi fácil de usar.")
        usability = st.radio("Facilidade de uso", [1, 2, 3, 4, 5], horizontal=True, index=2, key=f"usability_{key_base}", label_visibility="collapsed")
        st.markdown("**3.** Confio nas respostas e nas fontes apresentadas.")
        trust = st.radio("Confiança", [1, 2, 3, 4, 5], horizontal=True, index=2, key=f"trust_{key_base}", label_visibility="collapsed")
        if st.button("Enviar avaliação", key=f"send_survey_{key_base}", type="primary", disabled=not consent):
            payload = {
                "consent_accepted": bool(consent),
                "survey_type": survey_type,
                "module_id": module_id,
                "clarity_score": int(clarity or 3),
                "usability_score": int(usability or 3),
                "trust_score": int(trust or 3),
                "session_id": session_id,
            }
            result = _post_survey(payload)
            if result.get("status") in ("ok", "already_answered"):
                st.session_state[answered_key] = True
                st.success(result.get("message") or "Avaliação registrada. Obrigado!")
                st.rerun()
            else:
                st.error(result.get("message") or "Não foi possível registrar a avaliação.")


# --- BARRA LATERAL ---
with st.sidebar:
    if st.button(
        "Nova Conversa",
        width="stretch",
        key="nova_conversa",
        help="Limpa o histórico da sessão atual e começa uma nova conversa.",
    ):
        _clear_backend_session(session_id)
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.session_state.history_loaded = True
        st.session_state.session_id = str(uuid.uuid4())
        st.query_params["session_id"] = st.session_state.session_id
        st.rerun()

    if st.button(
        "Encerrar sessão e avaliar",
        width="stretch",
        key="encerrar_avaliar",
        help="Abre o questionário anônimo de avaliação da sessão.",
    ):
        st.session_state["show_session_survey"] = True

    if st.session_state.get("show_session_survey"):
        render_survey_panel("session", session_id, title="Avaliar experiência da sessão")

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Conversas")
    conversas = _load_sessions()
    if not conversas:
        st.caption("Nenhuma conversa salva ainda. Faça uma pergunta para começar.")
    for conversa in conversas:
        sid = conversa.get("session_id", "")
        titulo = conversa.get("title") or "Conversa sem título"
        ativa = sid == session_id
        rotulo = f":material/forum: {titulo}" if ativa else titulo
        col_titulo, col_menu = st.columns([4, 1])
        with col_titulo:
            st.button(
                rotulo,
                key=f"abrir_conv_{sid}",
                width="stretch",
                help="Abrir esta conversa",
                type="primary" if ativa else "secondary",
                on_click=_open_conversation,
                args=(sid,),
            )
        with col_menu:
            with st.popover("", key=f"menu_conv_{sid}", icon=":material/more_vert:"):
                st.text_input(
                    "Renomear",
                    value=titulo,
                    key=f"rename_input_{sid}",
                    max_chars=80,
                    label_visibility="collapsed",
                )
                st.button(
                    "Salvar título",
                    key=f"salvar_conv_{sid}",
                    width="stretch",
                    on_click=_rename_conversation,
                    args=(sid,),
                )
                st.download_button(
                    "Exportar Markdown",
                    data=_export_backend_markdown(sid) or "_Falha ao exportar._",
                    file_name=f"{titulo[:40]}.md".replace("/", "-"),
                    mime="text/markdown",
                    key=f"export_conv_{sid}",
                    width="stretch",
                )
                st.button(
                    "Excluir",
                    key=f"excluir_conv_{sid}",
                    width="stretch",
                    on_click=_delete_conversation,
                    args=(sid,),
                )

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Navegação")
    menu_selecionado = st.radio(
        "Ir para:",
        ("Tutor", "Trilha de Aprendizagem"),
        label_visibility="collapsed",
        key="nav_view",
    )

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.header("Configurações de Tutoria")

    nivel_selecionado = st.radio(
        "Nível de Proficiência:",
        ("Iniciante", "Avançado"),
        key="nivel_lateral",
        on_change=_sync_nivel_lateral,
        help="Iniciante: linguagem acessível e analogias. Avançado: termos técnicos e detalhes de arquitetura.",
    )

    modo_selecionado = st.radio(
        "Modo de estudo:",
        ("Explicação Direta", "Modo Socrático"),
        help="Explicação Direta: resposta objetiva. Modo Socrático: encerra com uma pergunta reflexiva.",
    )
    mode_api = "Socrático" if modo_selecionado == "Modo Socrático" else "Explicativo"

    st.toggle(
        "Modo escuro",
        key="modo_escuro",
        help="Alterna entre a aparência escura e clara da interface.",
    )

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    with st.expander("Administração", expanded=False):
        admin_token = st.text_input("ADMIN_TOKEN", type="password", key="admin_token_input")
        if st.button("Carregar lacunas", key="btn_admin_gaps", width="stretch") and admin_token:
            try:
                headers = {"X-Admin-Token": admin_token}
                resp = requests.get(f"{API_BASE_URL}/api/v1/admin/gaps", headers=headers, timeout=5)
                if resp.status_code == 200:
                    st.session_state["admin_gaps"] = resp.json()
                    csv_resp = requests.get(f"{API_BASE_URL}/api/v1/admin/gaps/export", headers=headers, timeout=5)
                    st.session_state["admin_gaps_csv"] = csv_resp.content if csv_resp.status_code == 200 else None
                else:
                    st.session_state["admin_gaps"] = None
                    st.session_state["admin_gaps_csv"] = None
                    st.error(f"Falha ao carregar ({resp.status_code}).")
            except requests.exceptions.RequestException:
                st.error("Não foi possível conectar à API.")
        gaps_data = st.session_state.get("admin_gaps")
        if gaps_data:
            gr = gaps_data.get("grounded_rate", {})
            st.caption(f"Ancoradas: {gr.get('grounded', 0)}/{gr.get('total', 0)}")
            gaps = gaps_data.get("gaps", [])
            if gaps:
                st.dataframe(gaps, width="stretch", hide_index=True)
            else:
                st.caption("Sem lacunas registradas.")
            csv_bytes = st.session_state.get("admin_gaps_csv")
            if csv_bytes:
                st.download_button(
                    "Baixar CSV anonimizado",
                    data=csv_bytes,
                    file_name="lacunas_acervo_anonimizado.csv",
                    mime="text/csv",
                    key="dl_admin_csv",
                    width="stretch",
                )

# Aplica o CSS da paleta escolhida pelo toggle "Modo escuro".
theme_type = "dark" if st.session_state.modo_escuro else "light"
st.markdown(get_styles(theme_type), unsafe_allow_html=True)

def render_full_header():
    """Cabecalho completo exibido apenas no estado inicial do Tutor."""
    st.markdown(
        f'<div class="header-centered"><div class="app-title">{APP_TITLE}</div>'
        f'<div class="app-subtitle">{APP_SUBTITLE}</div></div>',
        unsafe_allow_html=True,
    )


def render_compact_header():
    """Barra superior discreta exibida depois da primeira mensagem da conversa."""
    st.markdown(f'<div class="app-bar">{APP_TITLE}</div>', unsafe_allow_html=True)


def render_suggestion_cards():
    """Estado inicial do Tutor: cabecalho, seletor de nivel e grade de perguntas."""
    render_full_header()
    st.segmented_control(
        "Nível de Proficiência:",
        ("Iniciante", "Avançado"),
        key="nivel_principal",
        on_change=_sync_nivel_principal,
        width="stretch",
    )
    cards = st.columns(2)
    for idx, (axis, question) in enumerate(SUGGESTION_CARDS):
        with cards[idx % 2]:
            st.button(
                f"**{axis}**: {question}",
                key=f"sug_{idx}",
                width="stretch",
                wrap=True,
                on_click=submit_prompt,
                args=(question,),
            )


def _on_feedback(msg, idx: int):
    """Registra a avaliacao rapida (thumbs up ou thumbs down) no backend."""
    rating = "util" if st.session_state.get(f"fb_{idx}") == 1 else "nao_util"
    ok = _post_feedback(session_id, msg.get("message_id"), rating)
    if ok:
        st.toast("Feedback registrado.")


def render_sources_and_feedback(msg, idx: int):
    grounded = msg.get("grounded", False)
    badge_class = "badge-anchored" if grounded else "badge-out"
    badge_text = "Acervo curado" if grounded else "Fora do escopo"
    st.markdown(
        f'<span class="anchor-badge {badge_class}">{badge_text}</span>',
        unsafe_allow_html=True,
    )

    sources = msg.get("sources", [])
    with st.expander("Fontes consultadas"):
        if not sources:
            st.write("Nenhuma fonte retornada para esta resposta.")
        else:
            for src in sources:
                file_name = src.get("file", "Documento")
                axis = src.get("axis") or "Eixo não informado"
                page = src.get("page")
                page_txt = f", página {page}" if page is not None else ""
                score = src.get("score")
                score_txt = f", score {score}" if score is not None else ""
                st.write(f"- {file_name} ({axis}{page_txt}{score_txt})")
                excerpt = src.get("excerpt")
                if excerpt:
                    st.markdown(f"> {excerpt}")

    st.feedback("thumbs", key=f"fb_{idx}", on_change=_on_feedback, args=(msg, idx))


if menu_selecionado == "Trilha de Aprendizagem":
    progresso_atual = _load_module_progress(session_id)
    render_learning_path_page(
        on_select_prompt=start_module_study,
        session_id=session_id,
        api_base_url=API_BASE_URL,
        progress=progresso_atual,
        nivel=str(nivel_selecionado),
    )
    concluidos = [m for m, v in (progresso_atual or {}).items() if v.get("completed")]
    if concluidos:
        st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
        modulo_alvo = st.selectbox(
            "Módulo concluído para avaliar",
            concluidos,
            key="survey_module_target",
            help="Ao concluir um módulo, você pode registrar uma avaliação anônima.",
        )
        render_survey_panel(
            "module",
            session_id,
            module_id=modulo_alvo,
            title="Avaliar experiência do módulo",
        )

else:
    if st.session_state.messages:
        render_compact_header()
    else:
        render_suggestion_cards()

    for idx, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                render_sources_and_feedback(message, idx)

    if st.session_state.messages and st.session_state.messages[-1]["role"] == "assistant":
        last_question = ""
        for m in reversed(st.session_state.messages):
            if m["role"] == "user":
                last_question = m["content"]
                break
        last_answer = st.session_state.messages[-1]["content"]
        render_continuation_options(
            pergunta=last_question,
            resposta=last_answer,
            nivel=str(nivel_selecionado),
            on_select_prompt=submit_prompt,
        )

    # A legenda de rodapé do chat ("Respostas baseadas no acervo curado...")
    # e aplicada via CSS em get_styles, posicionada abaixo da barra de input.
    user_input = st.chat_input("Ex: O que é o Proof of Work?")
    prompt_to_process = None

    if user_input:
        prompt_to_process = user_input
    elif st.session_state.pending_prompt:
        prompt_to_process = st.session_state.pending_prompt
        st.session_state.pending_prompt = None

    if prompt_to_process:
        with st.chat_message("user"):
            st.markdown(prompt_to_process)
        st.session_state.messages.append({"role": "user", "content": prompt_to_process})

        payload = {
            "pergunta": prompt_to_process,
            "nivel": nivel_selecionado,
            "mode": mode_api,
            "session_id": session_id,
        }
        holder: dict = {}
        with st.chat_message("assistant"):
            try:
                texto_resposta = st.write_stream(_stream_from_api(payload, holder)) or ""
            except Exception as exc:
                holder.setdefault(
                    "error",
                    f"Falha ao receber a resposta em streaming ({type(exc).__name__}): {exc}",
                )
                texto_resposta = ""

            if holder.get("error"):
                st.error(holder["error"])
            else:
                meta = holder.get("meta", {})
                assistant_msg = {
                    "role": "assistant",
                    "content": texto_resposta,
                    "grounded": bool(meta.get("grounded", False)),
                    "sources": meta.get("sources", []),
                    "message_id": holder.get("message_id"),
                }
                st.session_state.messages.append(assistant_msg)
                st.rerun()
