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
API_HEALTH_URL = f"{API_BASE_URL}/health"
API_FEEDBACK_URL = f"{API_BASE_URL}/api/v1/feedback"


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


def _clear_backend_session(session_id: str):
    try:
        requests.delete(f"{API_BASE_URL}/api/v1/sessions/{session_id}", timeout=4)
    except requests.exceptions.RequestException:
        pass


def submit_prompt(prompt_text: str):
    st.session_state.pending_prompt = prompt_text
    st.rerun()


def start_module_study(prompt_text: str):
    """Leva automaticamente para a aba Tutor com a pergunta do módulo pronta."""
    st.session_state.pending_prompt = prompt_text
    st.session_state["nav_view"] = "Tutor"
    st.rerun()


# --- ESTADO DA SESSAO ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None
if "history_loaded" not in st.session_state:
    st.session_state.history_loaded = False

session_id = _ensure_session_id()

if not st.session_state.history_loaded:
    loaded = _load_history_from_backend(session_id)
    if loaded:
        st.session_state.messages = loaded
    st.session_state.history_loaded = True

# --- BARRA LATERAL ---
with st.sidebar:
    st.markdown("### Tutor IA")
    st.caption("Criptomoedas e Tecnologia Blockchain")
    st.caption("UFC - Campus Quixada")

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Navegação")
    menu_selecionado = st.radio(
        "Ir para:",
        ("Tutor", "Trilha de Aprendizagem", "Sobre o Projeto"),
        label_visibility="collapsed",
        key="nav_view",
    )

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.header("Configurações de Tutoria")

    nivel_selecionado = st.radio(
        "Nível de proficiência:",
        ("Iniciante", "Avançado"),
        help="Iniciante: linguagem acessivel e analogias. Avancado: termos tecnicos e detalhes de arquitetura.",
    )

    modo_selecionado = st.radio(
        "Modo de estudo:",
        ("Explicação Direta", "Modo Socrático"),
        help="Explicação Direta: resposta objetiva. Modo Socrático: encerra com uma pergunta reflexiva.",
    )
    mode_api = "Socrático" if modo_selecionado == "Modo Socrático" else "Explicativo"

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Trilha de Estudo")
    st.markdown("**01. Tecnologia Blockchain**")
    if st.button("O que é um Smart Contract?", width="stretch", key="trilha_sc"):
        submit_prompt("O que e um Smart Contract?")
    if st.button("Diferença entre Proof of Work e Proof of Stake", width="stretch", key="trilha_pos"):
        submit_prompt("Qual a diferença entre Proof of Work e Proof of Stake?")
    st.markdown("**02. Criptomoedas**")
    if st.button("Chave pública e chave privada na carteira", width="stretch", key="trilha_chaves"):
        submit_prompt("Para que servem a chave publica e a chave privada em uma carteira?")
    if st.button("Como funciona o modelo UTXO no Bitcoin", width="stretch", key="trilha_utxo"):
        submit_prompt("Como funciona o modelo UTXO no Bitcoin?")

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Status")
    health = _api_get(API_HEALTH_URL, timeout=1.5)
    if health:
        st.caption(f"API: {health.get('api', 'online')}")
        ollama = health.get("ollama", {})
        st.caption(f"Ollama: {'conectado' if ollama.get('connected') else 'indisponivel'}")
        chroma = health.get("chroma", {})
        st.caption(f"Base vetorial: {'ok' if chroma.get('exists') else 'nao encontrada'}")
    else:
        st.caption("API: indisponível")

    st.info("Este tutor não fornece recomendações financeiras.", icon=":material/info:")

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    if st.button("Nova Conversa", width="stretch"):
        _clear_backend_session(session_id)
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.session_state.history_loaded = True
        st.session_state.session_id = str(uuid.uuid4())
        st.query_params["session_id"] = st.session_state.session_id
        st.rerun()

# Aplica CSS minimo; cores base seguem o tema nativo do Streamlit (claro/escuro).
theme_type = "dark"
try:
    if st.context.theme and st.context.theme.type:
        theme_type = st.context.theme.type
except Exception:
    theme_type = "dark"
st.markdown(get_styles(theme_type), unsafe_allow_html=True)

# --- AREA PRINCIPAL ---
def render_header():
    st.markdown('<div class="app-title">Tutor IA: Criptomoedas e Tecnologia Blockchain</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Blockchain e criptomoedas explicadas na medida da sua dúvida.</div>',
        unsafe_allow_html=True,
    )


def render_sources_and_feedback(msg, idx: int):
    grounded = msg.get("grounded", False)
    label = "Baseado no acervo curado" if grounded else "Fora do escopo do acervo"
    st.caption(f"Ancoragem: {label}")

    sources = msg.get("sources", [])
    with st.expander("Fontes consultadas"):
        if not sources:
            st.write("Nenhuma fonte retornada para esta resposta.")
        else:
            for src in sources:
                file_name = src.get("file", "Documento")
                axis = src.get("axis") or "Eixo não informado"
                page = src.get("page")
                page_txt = f", pagina {page}" if page is not None else ""
                st.write(f"- {file_name} ({axis}{page_txt})")

    col1, col2, _ = st.columns([1, 1, 4])
    with col1:
        if st.button("Util", key=f"fb_util_{idx}", width="stretch"):
            ok = _post_feedback(session_id, msg.get("message_id"), "util")
            if ok:
                st.toast("Feedback registrado.")
    with col2:
        if st.button("Precisa melhorar", key=f"fb_nutil_{idx}", width="stretch"):
            ok = _post_feedback(session_id, msg.get("message_id"), "nao_util")
            if ok:
                st.toast("Feedback registrado.")


if menu_selecionado == "Sobre o Projeto":
    render_header()
    render_about_page()

elif menu_selecionado == "Trilha de Aprendizagem":
    render_header()
    render_learning_path_page(on_select_prompt=start_module_study)

else:
    render_header()

    if not st.session_state.messages:
        st.markdown(
            """
            <div class="welcome-card">
                <div class="welcome-title">Bem-vindo ao tutor</div>
                <div class="welcome-subtitle">
                    Escolha uma pergunta na trilha lateral ou digite sua dúvida abaixo.
                    Eixos temáticos: <strong>01. Tecnologia Blockchain</strong> e <strong>02. Criptomoedas</strong>.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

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
            nivel=nivel_selecionado,
            on_select_prompt=submit_prompt,
        )

    user_input = st.chat_input("Ex: O que e o Proof of Work?")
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

        with st.chat_message("assistant"):
            with st.spinner(f"Consultando a base ({nivel_selecionado}, {modo_selecionado})..."):
                try:
                    payload = {
                        "pergunta": prompt_to_process,
                        "nivel": nivel_selecionado,
                        "mode": mode_api,
                        "session_id": session_id,
                    }
                    response = requests.post(API_CHAT_URL, json=payload, timeout=90)

                    if response.status_code == 200:
                        data = response.json()
                        texto_resposta = data.get("resposta") or data.get("answer", "")
                        assistant_msg = {
                            "role": "assistant",
                            "content": texto_resposta,
                            "grounded": data.get("grounded", False),
                            "sources": data.get("sources", []),
                            "message_id": None,
                        }
                        st.markdown(texto_resposta)
                        st.session_state.messages.append(assistant_msg)
                        st.rerun()
                    else:
                        detail = response.text
                        try:
                            detail = response.json().get("detail", detail)
                        except Exception:
                            pass
                        st.error(f"Erro na API ({response.status_code}): {detail}")
                except requests.exceptions.RequestException:
                    st.error("Servico indisponivel no momento. Verifique se a API FastAPI esta em execucao na porta 8000.")
