import streamlit as st
import requests

from src.presentation.styles import get_styles
from src.presentation.components import (
    render_continuation_options,
    render_about_page,
    render_learning_path_page,
)

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Tutor IA - Web3",
    page_icon="🪙",
    layout="centered",
    initial_sidebar_state="expanded",
)

API_URL = "http://localhost:8000/api/v1/chat"

# --- ESTADO DA SESSÃO ---
if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

if "theme" not in st.session_state:
    st.session_state.theme = "dark"


def submit_prompt(prompt_text: str):
    st.session_state.pending_prompt = prompt_text
    st.rerun()


# --- BARRA LATERAL (NAVEGAÇÃO E CONFIGURAÇÕES) ---
with st.sidebar:
    st.markdown("### Navegação")
    menu_selecionado = st.radio(
        "Ir para:",
        ("Tutor", "Trilha de Aprendizagem", "Sobre o Projeto"),
        label_visibility="collapsed",
    )

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    st.header("⚙️ Configurações de Tutoria")

    nivel_selecionado = st.radio(
        "Selecione o nível de dificuldade:",
        ("Iniciante", "Avançado"),
        help="Iniciante: linguagem acessível. Avançado: terminologia técnica e detalhes de arquitetura.",
    )

    tema_escuro = st.toggle("Modo escuro", value=(st.session_state.theme == "dark"))
    st.session_state.theme = "dark" if tema_escuro else "light"

    st.markdown('<div class="academic-divider"></div>', unsafe_allow_html=True)
    if st.button("Limpar Histórico de Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.rerun()

# Aplica tema (claro/escuro) com tom azul
st.markdown(get_styles(st.session_state.theme), unsafe_allow_html=True)

# --- ÁREA PRINCIPAL ---
if menu_selecionado == "Sobre o Projeto":
    st.markdown('<div class="app-title">🪙 Tutor IA: Cripto & Blockchain</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Faça perguntas sobre os documentos da base de conhecimento e veja a IA adaptar a didática ao seu nível.</div>',
        unsafe_allow_html=True,
    )
    render_about_page()

elif menu_selecionado == "Trilha de Aprendizagem":
    st.markdown('<div class="app-title">🪙 Tutor IA: Cripto & Blockchain</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Faça perguntas sobre os documentos da base de conhecimento e veja a IA adaptar a didática ao seu nível.</div>',
        unsafe_allow_html=True,
    )
    render_learning_path_page(on_select_prompt=submit_prompt)

else:
    st.markdown('<div class="app-title">🪙 Tutor IA: Cripto & Blockchain</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Faça perguntas sobre os documentos da base de conhecimento e veja a IA adaptar a didática ao seu nível.</div>',
        unsafe_allow_html=True,
    )

    # Exibe o histórico de mensagens
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Renderiza opções de continuidade após a última resposta do tutor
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

    # Captura prompt digitado ou acionado via botões de sugestão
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

        with st.chat_message("assistant"):
            with st.spinner(f"Consultando API (Nível: {nivel_selecionado})..."):
                try:
                    payload = {
                        "pergunta": prompt_to_process,
                        "nivel": nivel_selecionado,
                    }
                    response = requests.post(API_URL, json=payload, timeout=60)

                    if response.status_code == 200:
                        texto_resposta = response.json()["resposta"]
                        st.markdown(texto_resposta)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": texto_resposta}
                        )
                        st.rerun()
                    else:
                        st.error(f"Erro na API: {response.status_code} - {response.text}")
                except requests.exceptions.ConnectionError:
                    st.error(
                        "Não foi possível conectar à API. Verifique se o servidor FastAPI (uvicorn) está rodando em localhost:8000."
                    )
