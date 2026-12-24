import streamlit as st
import requests
from typing import Callable, Optional

from src.application.study_suggestions import get_continuation_prompts


def _start_quiz(module_id: str) -> None:
    """Prepara o estado do micro-quiz para o modulo indicado."""
    st.session_state.quiz_module = module_id
    st.session_state.quiz_data = None
    st.session_state.quiz_result = None


def _render_progresso(modulo_id: str, progress: Optional[dict]) -> None:
    """Indicador simples de progresso do modulo no micro-quiz."""
    stats = (progress or {}).get(modulo_id)
    if not stats or not stats.get("attempts"):
        st.caption("Progresso do quiz: nenhuma resposta registrada.")
        return
    razao = stats["correct_answers"] / stats["attempts"]
    st.progress(
        razao,
        text=f"Quiz: {stats['correct_answers']} de {stats['attempts']} respostas corretas",
    )
    if stats.get("completed"):
        st.caption("Módulo concluído: ao menos uma resposta correta.")


def render_quiz_panel(
    modulo_id: str,
    session_id: str,
    api_base_url: str,
    nivel: str,
) -> None:
    """Fluxo do micro-quiz: gera a pergunta, recebe a resposta e corrige."""
    if st.session_state.get("quiz_data") is None:
        with st.spinner("Gerando a pergunta de diagnóstico..."):
            try:
                resp = requests.post(
                    f"{api_base_url}/api/v1/quiz/generate",
                    json={"module_id": modulo_id, "level": nivel},
                    timeout=90,
                )
            except requests.exceptions.RequestException:
                st.error(
                    "Serviço indisponível no momento. Verifique se a API FastAPI está em execução na porta 8000."
                )
                return
        if resp.status_code != 200:
            detail = resp.text
            try:
                detail = resp.json().get("detail", detail)
            except Exception:
                pass
            st.error(f"Erro ao gerar a pergunta ({resp.status_code}): {detail}")
            return
        st.session_state.quiz_data = resp.json()

    quiz = st.session_state.quiz_data
    st.markdown(f"**{quiz['question']}**")

    selecionada = st.radio(
        "Alternativas:",
        options=list(quiz["options"].keys()),
        format_func=lambda letra: f"{letra}) {quiz['options'][letra]}",
        key=f"quiz_opt_{quiz['quiz_id']}",
        index=None,
        label_visibility="collapsed",
    )

    col_responder, col_fechar = st.columns(2)
    with col_responder:
        if st.button(
            "Responder",
            key=f"quiz_submit_{quiz['quiz_id']}",
            width="stretch",
            type="primary",
            disabled=selecionada is None,
        ):
            try:
                resp = requests.post(
                    f"{api_base_url}/api/v1/quiz/answer",
                    json={
                        "session_id": session_id,
                        "module_id": modulo_id,
                        "quiz_id": quiz["quiz_id"],
                        "selected_option": selecionada,
                    },
                    timeout=30,
                )
            except requests.exceptions.RequestException:
                st.error("Serviço indisponível ao registrar a resposta.")
                return
            if resp.status_code != 200:
                detail = resp.text
                try:
                    detail = resp.json().get("detail", detail)
                except Exception:
                    pass
                st.error(f"Erro ao registrar a resposta ({resp.status_code}): {detail}")
                return
            st.session_state.quiz_result = resp.json()
            st.rerun()
    with col_fechar:
        if st.button("Fechar", key=f"quiz_close_{quiz['quiz_id']}", width="stretch"):
            _start_quiz("")
            st.rerun()

    resultado = st.session_state.get("quiz_result")
    if resultado:
        if resultado.get("correct"):
            st.success("Resposta correta.")
        else:
            st.error("Resposta incorreta.")
        correto = resultado.get("correct_option", "")
        texto_correto = quiz["options"].get(correto, "")
        st.write(f"Resposta correta: {correto}) {texto_correto}")
        if resultado.get("explanation"):
            st.caption(resultado["explanation"])
        progresso = resultado.get("progress") or {}
        if progresso:
            st.caption(
                f"Progresso do módulo: {progresso.get('correct_answers', 0)} "
                f"de {progresso.get('attempts', 0)} respostas corretas."
            )
        if st.button("Nova pergunta", key=f"quiz_again_{quiz['quiz_id']}", width="stretch"):
            st.session_state.quiz_data = None
            st.session_state.quiz_result = None
            st.rerun()


def render_continuation_options(
    pergunta: str, resposta: str, nivel: str, on_select_prompt: Callable[[str], None]
) -> None:
    """Renderiza sugestões de aprofundamento e próximos passos."""
    sugestoes = get_continuation_prompts(pergunta, resposta, nivel)
    if not sugestoes:
        return

    st.markdown(
        '<div class="continuation-label">Próximos passos de estudo sugeridos</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(len(sugestoes))

    for idx, prompt_texto in enumerate(sugestoes):
        with cols[idx]:
            if st.button(prompt_texto, key=f"cont_prompt_{idx}", width="stretch"):
                on_select_prompt(prompt_texto)


def render_about_page() -> None:
    """Exibe painel institucional do projeto acadêmico."""
    st.markdown("### Sobre o Projeto")
    st.markdown(
        """
Este sistema é parte do Trabalho de Conclusão de Curso (TCC) em **Engenharia de Software** pela **Universidade Federal do Ceará (UFC - Campus Quixadá)**.

**Objetivo:**
Investigar o papel de Agentes de Inteligência Artificial e Recuperação Aumentada de Geração (RAG) no ensino personalizado de conceitos fundamentais de Blockchain e Criptomoedas.

**Características Arquiteturais:**
- **Privacidade e Autonomia:** Modelos locais executados via Ollama (Llama 3.1 8B e Nomic Embed Text).
- **Ancoragem Documental:** Base vetorial em ChromaDB com curadoria de artigos acadêmicos, monografias e whitepapers originais.
- **Adaptação de Nível:** Ajuste dinâmico entre linguagem acessível (Iniciante) e densidade técnica arquitetural (Avançado).
- **Sem especulação financeira:** O sistema foca estritamente em aspectos técnicos, criptográficos e arquiteturais de sistemas descentralizados.
        """
    )


def render_learning_path_page(
    on_select_prompt: Callable[[str], None],
    session_id: str = "",
    api_base_url: str = "http://localhost:8000",
    progress: Optional[dict] = None,
    nivel: str = "Iniciante",
) -> None:
    """Exibe trilha de aprendizagem estruturada com progresso e micro-quiz."""
    st.markdown("### Trilha de Aprendizagem Recomendada")
    st.markdown("Siga a progressão conceitual sugerida ou explore diretamente os tópicos:")

    etapas = [
        {
            "modulo": "Módulo 1 - Fundamentos e Redes Descentralizadas",
            "desc": "Conceito de livro-razão distribuído, redes P2P e propriedades dos blocos.",
            "perguntas": [
                "Como funciona uma rede descentralizada P2P e qual o papel dos nós?",
                "O que torna um bloco imutável depois de encadeado na blockchain?",
            ],
            "prompt": "Como funciona uma rede descentralizada P2P e qual o papel dos nós?",
        },
        {
            "modulo": "Módulo 2 - Mecanismos de Consenso",
            "desc": "Proof of Work, mineração, Proof of Stake e segurança de estado.",
            "perguntas": [
                "Qual a diferença entre Proof of Work e Proof of Stake em termos de segurança e energia?",
                "Como um consenso é alcançado sem uma autoridade central no sistema?",
            ],
            "prompt": "Qual a diferença entre Proof of Work e Proof of Stake em termos de segurança e energia?",
        },
        {
            "modulo": "Módulo 3 - Criptografia Assimétrica e Custódia",
            "desc": "Pares de chaves, derivação de endereços e segurança de carteiras digitais.",
            "perguntas": [
                "Como funcionam as chaves pública e privada para assinar transações?",
                "Por que quem perde a chave privada perde o acesso aos fundos da carteira?",
            ],
            "prompt": "Como funcionam as chaves pública e privada para assinar transações?",
        },
        {
            "modulo": "Módulo 4 - Modelos de Transação e Contabilidade",
            "desc": "Modelo UTXO (Bitcoin) versus Modelo de Contas com balanço global (Ethereum).",
            "perguntas": [
                "Como funciona o modelo UTXO no Bitcoin?",
                "Quais as vantagens de paralelismo do modelo UTXO frente ao modelo de contas?",
            ],
            "prompt": "Quais as vantagens de paralelismo do modelo UTXO frente ao modelo de contas?",
        },
        {
            "modulo": "Módulo 5 - Contratos Inteligentes e Máquina Virtual",
            "desc": "Execução determinística, EVM, bytecode e mecanismos de taxa (Gas).",
            "perguntas": [
                "O que são smart contracts e por que sua execução precisa ser determinística?",
                "Como o EVM executa bytecode e qual o papel do mecanismo de Gas?",
            ],
            "prompt": "O que são smart contracts e por que sua execução precisa ser determinística?",
        },
    ]

    for idx, etapa in enumerate(etapas):
        modulo_id = f"modulo_{idx + 1}"
        with st.expander(str(etapa["modulo"]), expanded=(idx == 0)):
            st.write(etapa["desc"])
            _render_progresso(modulo_id, progress)
            st.caption("Perguntas sugeridas:")
            for q_idx, pergunta in enumerate(etapa["perguntas"]):
                st.button(
                    pergunta,
                    key=f"path_q_{idx}_{q_idx}",
                    width="stretch",
                    wrap=True,
                    on_click=on_select_prompt,
                    args=(pergunta,),
                )
            st.button(
                "Estudar este módulo",
                key=f"path_btn_{idx}",
                type="primary",
                width="stretch",
                on_click=on_select_prompt,
                args=(etapa["prompt"],),
            )

            if st.session_state.get("quiz_module") == modulo_id:
                render_quiz_panel(
                    modulo_id=modulo_id,
                    session_id=session_id,
                    api_base_url=api_base_url,
                    nivel=nivel,
                )
            else:
                st.button(
                    "Testar meu conhecimento",
                    key=f"quiz_start_{idx}",
                    width="stretch",
                    on_click=_start_quiz,
                    args=(modulo_id,),
                )
