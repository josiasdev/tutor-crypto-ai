import streamlit as st
from typing import Callable

from src.application.study_suggestions import get_continuation_prompts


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


def render_learning_path_page(on_select_prompt: Callable[[str], None]) -> None:
    """Exibe trilha de aprendizagem estruturada."""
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
        with st.expander(etapa["modulo"], expanded=(idx == 0)):
            st.write(etapa["desc"])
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
