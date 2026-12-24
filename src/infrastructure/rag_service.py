import os
from typing import List, Dict, Any, Iterator, Optional

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda


REFUSAL_MESSAGE = (
    "Nao encontrei suporte suficiente no acervo documental curado para responder com seguranca. "
    "Tente reformular a pergunta dentro dos eixos de Criptomoedas e Tecnologia Blockchain, "
    "ou escolha um tema da trilha de estudo."
)


def formatar_docs(docs) -> str:
    """Funcao auxiliar para juntar o texto dos documentos recuperados."""
    return "\n\n".join(doc.page_content for doc in docs)


def _safe_page(metadata: dict):
    page = metadata.get("page")
    if page is None:
        return None
    try:
        page_int = int(page)
    except (TypeError, ValueError):
        return None
    # PyPDF usa indice 0 em muitos casos; exibimos 1-based quando possivel.
    return page_int + 1 if page_int >= 0 else None


def _source_from_doc(doc, score: float = None) -> Dict[str, Any]:
    metadata = doc.metadata or {}
    source_path = metadata.get("source", "")
    file_name = os.path.basename(source_path) if source_path else ""
    axis = metadata.get("axis")
    if not axis and source_path:
        # Deriva eixo do caminho quando metadado nao existir (base legada).
        parts = os.path.normpath(source_path).split(os.sep)
        for part in parts:
            if part.startswith("01_") or part.startswith("02_"):
                axis = part
                break
    return {
        "file": file_name or "Documento nao identificado",
        "page": _safe_page(metadata),
        "axis": axis,
        "score": round(float(score), 4) if score is not None else None,
    }


class TutorRAGService:
    def __init__(self, chroma_path: str = "crypto_db"):
        self.chroma_path = chroma_path
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.llm_model = os.getenv("LLM_MODEL", "llama3.1:8b")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "nomic-embed-text:latest")
        self.top_k = int(os.getenv("RAG_TOP_K", "3"))
        self.score_threshold = float(os.getenv("RAG_SCORE_THRESHOLD", "0.25"))
        self._configurar_chain()

    def _configurar_chain(self):
        embeddings = OllamaEmbeddings(model=self.embedding_model, base_url=self.ollama_base_url)
        self.vectorstore = Chroma(persist_directory=self.chroma_path, embedding_function=embeddings)
        self.retriever = self.vectorstore.as_retriever(search_kwargs={"k": self.top_k})

        self.llm = ChatOllama(model=self.llm_model, temperature=0.3, base_url=self.ollama_base_url)

        system_prompt = (
            "Voce e um tutor academico especializado em Criptomoedas e Tecnologia Blockchain. "
            "Responda apenas com base no contexto recuperado. "
            "Se a resposta nao estiver sustentada pelo contexto, diga claramente que nao encontrou no material. "
            "Nao faca previsoes de preco, nao de dicas financeiras e nao faca recomendacoes de investimento. "
            "Nunca invente referencias ou fatos ausentes do contexto. "
            "Nivel do estudante: {nivel_usuario}. "
            "Modo de estudo: {modo_estudo}. "
            "Se o nivel for 'Iniciante', use analogias cotidianas, explique termos tecnicos antes de usa-los, "
            "use frases diretas e progressao clara. "
            "Se o nivel for 'Avancado', use linguagem tecnica precisa (criptografia assimetrica, assinaturas digitais, "
            "modelos UTXO e Contas, PoW/PoS, staking/slashing, EVM/gas, execucao deterministica) e exemplos arquiteturais concretos. "
            "Se o modo for 'Socratico', encerre com uma unica pergunta reflexiva ou micro-desafio diagnostico. "
            "Se o modo for 'Explicativo', nao inclua pergunta reflexiva final obrigatoria. "
            "\n\nContexto extraido do acervo:\n{context}"
        )

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
        ])

        extrair_pergunta = RunnableLambda(lambda x: x["input"])
        self.rag_chain = (
            {
                "context": extrair_pergunta | self.retriever | formatar_docs,
                "input": RunnablePassthrough() | extrair_pergunta,
                "nivel_usuario": RunnableLambda(lambda x: x["nivel_usuario"]),
                "modo_estudo": RunnableLambda(lambda x: x.get("modo_estudo", "Explicativo")),
            }
            | self.prompt
            | self.llm
            | StrOutputParser()
        )

        # Chain de geracao usada pelo streaming (prompt | llm, sem parser).
        self.generation_chain = self.prompt | self.llm

    def _recuperar_com_score(self, pergunta: str) -> List[Any]:
        # Preferencia: relevance scores (0..1, maior = melhor)
        try:
            docs_scores = self.vectorstore.similarity_search_with_relevance_scores(pergunta, k=self.top_k)
            normalized = []
            for doc, score in docs_scores:
                normalized.append((doc, float(score)))
            if normalized:
                return normalized
        except Exception:
            pass

        # Fallback: distancia (menor = melhor), convertida para relevancia aproximada.
        try:
            docs_scores = self.vectorstore.similarity_search_with_score(pergunta, k=self.top_k)
            normalized = []
            for doc, distance in docs_scores:
                distance = float(distance)
                relevance = 1.0 / (1.0 + max(distance, 0.0))
                normalized.append((doc, relevance))
            return normalized
        except Exception:
            return []

    def _filtrar_por_limiar(self, docs_scores):
        relevantes = [(doc, score) for doc, score in docs_scores if score >= self.score_threshold]
        return relevantes

    def gerar_resposta_com_fontes(self, pergunta: str, nivel: str, mode: str = "Explicativo") -> Dict[str, Any]:
        docs_scores = self._recuperar_com_score(pergunta)
        relevantes = self._filtrar_por_limiar(docs_scores)

        if not relevantes:
            return {
                "answer": REFUSAL_MESSAGE,
                "sources": [],
                "grounded": False,
            }

        context = formatar_docs([doc for doc, _ in relevantes])
        sources = [_source_from_doc(doc, score) for doc, score in relevantes]

        resposta = (self.prompt | self.llm | StrOutputParser()).invoke({
            "input": pergunta,
            "nivel_usuario": nivel,
            "modo_estudo": mode,
            "context": context,
        })

        return {
            "answer": resposta,
            "sources": sources,
            "grounded": True,
        }

    def gerar_resposta(self, pergunta: str, nivel: str) -> str:
        """Compatibilidade: retorna apenas texto."""
        resultado = self.gerar_resposta_com_fontes(pergunta=pergunta, nivel=nivel, mode="Explicativo")
        return resultado["answer"]

    def stream_answer(
        self,
        pergunta: str,
        nivel: str,
        mode: str = "Explicativo",
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Gera a resposta em streaming como um gerador de eventos.

        Eventos emitidos:
        - meta: ancoragem (grounded), fontes e consulta efetivamente usada;
        - token: fragmentos progressivos do texto gerado pelo LLM.

        O evento `done` (com o message_id) e emitido pelo caso de uso ao
        final do gerador. Quando nenhum chunk atinge o limiar de relevancia,
        emite `meta` com grounded False e um unico token com a recusa
        pedagogica padronizada, sem chamar o LLM.
        """
        docs_scores = self._recuperar_com_score(pergunta)
        relevantes = self._filtrar_por_limiar(docs_scores)

        if not relevantes:
            yield {
                "type": "meta",
                "grounded": False,
                "sources": [],
                "rewritten_query": pergunta,
            }
            yield {"type": "token", "content": REFUSAL_MESSAGE}
            return

        context = formatar_docs([doc for doc, _ in relevantes])
        sources = [_source_from_doc(doc, score) for doc, score in relevantes]
        yield {
            "type": "meta",
            "grounded": True,
            "sources": sources,
            "rewritten_query": pergunta,
        }

        # Chain LCEL em modo streaming (token a token).
        chain = self.generation_chain
        inputs = {
            "input": pergunta,
            "nivel_usuario": nivel,
            "modo_estudo": mode,
            "context": context,
        }
        for chunk in chain.stream(inputs):
            text = chunk if isinstance(chunk, str) else getattr(chunk, "content", "")
            if text:
                yield {"type": "token", "content": text}
