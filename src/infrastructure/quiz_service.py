"""Geracao de micro-quiz diagnostico por modulo da trilha de aprendizagem.

O servico recupera os chunks do eixo correspondente ao modulo, pede ao LLM
uma pergunta objetiva de multipla escolha em JSON estruturado e mantem as
perguntas geradas em um registro em memoria para validar as respostas.
"""

import json
import re
import uuid
from typing import Any, Dict, List

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from src.infrastructure.rag_service import _source_from_doc

# Mapeia cada modulo da trilha para o eixo tematico do acervo e uma
# consulta de recuperacao representativa dos topicos do modulo.
MODULOS: Dict[str, Dict[str, str]] = {
    "modulo_1": {
        "titulo": "Fundamentos e Redes Descentralizadas",
        "axis": "01_Tecnologia_Blockchain",
        "query": "livro razao distribuido redes P2P blocos encadeados hash",
    },
    "modulo_2": {
        "titulo": "Mecanismos de Consenso",
        "axis": "01_Tecnologia_Blockchain",
        "query": "Proof of Work Proof of Stake consenso mineracao validacao",
    },
    "modulo_3": {
        "titulo": "Criptografia Assimetrica e Custodia",
        "axis": "02_Criptomoedas",
        "query": "chaves publica privada carteiras assinaturas digitais custodia",
    },
    "modulo_4": {
        "titulo": "Modelos de Transacao e Contabilidade",
        "axis": "02_Criptomoedas",
        "query": "UTXO modelo de contas transacoes saldo balanco",
    },
    "modulo_5": {
        "titulo": "Contratos Inteligentes e Maquina Virtual",
        "axis": "01_Tecnologia_Blockchain",
        "query": "contratos inteligentes EVM gas execucao deterministica",
    },
}

OPCOES_VALIDAS = ("A", "B", "C", "D")

QUIZ_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "Voce e um tutor academico de Criptomoedas e Tecnologia Blockchain. "
        "Gere UMA pergunta objetiva de multipla escolha com exatamente 4 alternativas "
        "(chaves A, B, C e D), com base exclusivamente no contexto do acervo apresentado. "
        "Nivel do estudante: {nivel}. "
        "Adapte a densidade tecnica ao nivel: para 'Iniciante' use linguagem acessivel; "
        "para 'Avançado' use termos tecnicos precisos. "
        "Inclua uma explicacao curta da resposta correta, tambem baseada no contexto. "
        "Responda SOMENTE com um JSON valido, sem markdown e sem comentarios, no formato: "
        '{{"question": "...", "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}}, '
        '"correct_option": "A", "explanation": "..."}}',
    ),
    (
        "human",
        "Modulo: {modulo}\n\nContexto do acervo:\n{contexto}",
    ),
])


def parse_quiz_json(raw: str) -> Dict[str, Any]:
    """Extrai e valida o JSON da pergunta gerado pelo LLM.

    Aceita resposta crua ou envolta em cercas de codigo (```json ... ```).
    Levanta ValueError quando o formato nao for utilizavel.
    """
    texto = (raw or "").strip()
    cercas = re.findall(r"```(?:json)?\s*(.*?)```", texto, flags=re.DOTALL)
    if cercas:
        texto = cercas[0].strip()

    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio == -1 or fim == -1 or fim <= inicio:
        raise ValueError("Resposta do LLM sem JSON utilizavel.")

    try:
        dados = json.loads(texto[inicio : fim + 1])
    except ValueError as exc:
        raise ValueError(f"JSON invalido na resposta do LLM: {exc}") from exc

    if not isinstance(dados, dict):
        raise ValueError("JSON do quiz deve ser um objeto.")

    pergunta = str(dados.get("question", "")).strip()
    options_raw = dados.get("options")
    correto = str(dados.get("correct_option", "")).strip().upper()
    explicacao = str(dados.get("explanation", "")).strip()

    if not pergunta:
        raise ValueError("Quiz sem pergunta.")
    if not isinstance(options_raw, dict) or len(options_raw) != 4:
        raise ValueError("Quiz deve ter exatamente 4 alternativas.")
    if correto not in OPCOES_VALIDAS:
        raise ValueError("correct_option deve ser A, B, C ou D.")

    options = {}
    for letra in OPCOES_VALIDAS:
        valor = options_raw.get(letra) or options_raw.get(letra.lower())
        if not valor:
            raise ValueError(f"Alternativa {letra} ausente.")
        options[letra] = str(valor).strip()

    return {
        "question": pergunta,
        "options": options,
        "correct_option": correto,
        "explanation": explicacao,
    }


class TutorQuizService:
    """Gera e corrige micro-quizzes de diagnostico por modulo."""

    def __init__(self, rag_service):
        self.rag_service = rag_service
        self.chain = QUIZ_PROMPT | rag_service.llm | StrOutputParser()
        # Registro em memoria das perguntas geradas (quiz_id -> payload).
        self._registry: Dict[str, Dict[str, Any]] = {}

    def _recuperar_chunks(self, module_id: str) -> List[Any]:
        config = MODULOS[module_id]
        vectorstore = self.rag_service.vectorstore

        # 1) Preferencia: filtro pelo metadado de eixo (base recem ingerida).
        try:
            docs = list(
                vectorstore.similarity_search(
                    config["query"], k=6, filter={"axis": config["axis"]}
                )
            )
        except Exception:
            docs = []
        if docs:
            return docs

        # 2) Base legada sem metadado de eixo: filtra pelo caminho do arquivo
        #    (data/01_Tecnologia_Blockchain/... ou data/02_Criptomoedas/...).
        try:
            candidatos = list(vectorstore.similarity_search(config["query"], k=20))
        except Exception:
            return []
        if not candidatos:
            return []
        marcador = f"/{config['axis']}/"
        no_eixo = [
            doc
            for doc in candidatos
            if marcador in str((doc.metadata or {}).get("source", ""))
        ]
        return no_eixo or candidatos

    def gerar_quiz(self, module_id: str, level: str) -> Dict[str, Any]:
        """Gera uma pergunta para o modulo e a registra para validacao futura."""
        if module_id not in MODULOS:
            raise ValueError(f"Modulo desconhecido: {module_id}")

        docs = self._recuperar_chunks(module_id)
        if not docs:
            raise ValueError("Nenhum trecho disponivel no acervo para este modulo.")

        contexto = "\n\n".join(doc.page_content for doc in docs)
        payload_llm = {
            "nivel": level,
            "modulo": MODULOS[module_id]["titulo"],
            "contexto": contexto,
        }

        dados = None
        ultimo_erro = None
        for _ in range(2):  # uma repeticao em caso de JSON invalido
            try:
                raw = self.chain.invoke(payload_llm)
                dados = parse_quiz_json(raw)
                break
            except ValueError as exc:
                ultimo_erro = exc
        if dados is None:
            raise ValueError(f"Nao foi possivel gerar a pergunta: {ultimo_erro}")

        quiz_id = uuid.uuid4().hex
        quiz = {
            "quiz_id": quiz_id,
            "module_id": module_id,
            "question": dados["question"],
            "options": dados["options"],
            "correct_option": dados["correct_option"],
            "explanation": dados["explanation"],
            "sources": [_source_from_doc(doc) for doc in docs],
        }
        self._registry[quiz_id] = quiz

        # Ao cliente: sem a resposta correta (fica no registro do servidor).
        return {
            "quiz_id": quiz_id,
            "module_id": module_id,
            "question": quiz["question"],
            "options": quiz["options"],
            "sources": quiz["sources"],
        }

    def responder_quiz(self, quiz_id: str, selected_option: str) -> Dict[str, Any]:
        """Valida a alternativa escolhida contra a resposta registrada."""
        quiz = self._registry.get(quiz_id)
        if quiz is None:
            raise KeyError(quiz_id)
        correto = selected_option == quiz["correct_option"]
        return {
            "correct": correto,
            "correct_option": quiz["correct_option"],
            "explanation": quiz["explanation"],
            "sources": quiz["sources"],
        }
