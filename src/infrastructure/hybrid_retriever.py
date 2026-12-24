"""Busca hibrida sobre o acervo: vetor denso (ChromaDB) + lexica (BM25).

A fusao dos dois rankings usa Reciprocal Rank Fusion (RRF):

    score_rrf = sum(1 / (k + rank_i))   com k = 60

O modo de recuperacao e escolhido pela variavel de ambiente
``RAG_RETRIEVER_MODE`` (``vector``, ``bm25`` ou ``hybrid``), com padrao
``hybrid``.
"""

import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

DEFAULT_MODE = "hybrid"
RRF_K = 60
VALID_MODES = ("vector", "bm25", "hybrid")


def ler_modo_recuperacao() -> str:
    """Le RAG_RETRIEVER_MODE do ambiente com validacao e padrao hybrid."""
    modo = os.getenv("RAG_RETRIEVER_MODE", DEFAULT_MODE).strip().lower()
    return modo if modo in VALID_MODES else DEFAULT_MODE


def rrf_fuse(rankings: List[List[Any]], k: int = RRF_K) -> List[Tuple[Any, float]]:
    """Funde varias listas ordenadas por Reciprocal Rank Fusion.

    Para cada item, soma ``1 / (k + rank)`` em toda lista em que ele
    aparece. Quanto menor o rank (melhor posicao), maior a contribuicao.
    Retorna pares (item, score) do maior para o menor score.
    """
    scores: Dict[Any, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


def normalizar_bm25(score: float) -> float:
    """Converte o escore BM25 (nao limitado) para o intervalo 0..1."""
    score = max(float(score), 0.0)
    return score / (1.0 + score)


def chunk_key(doc: Document) -> Tuple[str, Any, Any]:
    """Chave de identidade do chunk: texto + fonte + pagina."""
    metadata = doc.metadata or {}
    return (doc.page_content or "", metadata.get("source"), metadata.get("page"))


class HybridRetriever:
    """Combina a busca vetorial densa com a busca lexica BM25 via RRF.

    - ``mode=vector``: apenas a busca densa (comportamento legado);
    - ``mode=bm25``: apenas a busca lexica;
    - ``mode=hybrid``: fusao RRF dos dois rankings.

    No modo hibrido o score devolvido e a relevancia densa quando o item
    veio da busca vetorial; itens exclusivos do BM25 usam o escore BM25
    normalizado (``s / (1 + s)``). Assim o limiar de relevancia
    (RAG_SCORE_THRESHOLD) mantem a semantica de ancoragem: perguntas fora
    do escopo continuam sendo recusadas mesmo no modo hibrido.

    O corpus lexico e carregado uma unica vez a partir dos metadados ja
    indexados no ChromaDB, sem reprocessar os PDFs. Falhas de carga fazem
    o retriever degradar para a busca vetorial.
    """

    def __init__(
        self,
        vectorstore: Any,
        vector_search_fn: Callable[[str], List[Tuple[Document, float]]],
        top_k: int = 3,
        k_rrf: int = RRF_K,
    ):
        self.vectorstore = vectorstore
        self.vector_search_fn = vector_search_fn
        self.top_k = top_k
        self.k_rrf = k_rrf
        self._corpus: List[Tuple[str, Dict[str, Any]]] = []
        self._bm25: Optional[BM25Okapi] = None
        self._loaded = False

    @staticmethod
    def _tokenize(texto: str) -> List[str]:
        return re.findall(r"[\w]+", (texto or "").lower(), flags=re.UNICODE)

    def _ensure_corpus(self) -> None:
        """Carrega (uma vez) os chunks do ChromaDB para indexar com BM25."""
        if self._loaded:
            return
        self._loaded = True
        try:
            data = self.vectorstore.get(include=["documents", "metadatas"])
            if not isinstance(data, dict):
                return
            texts = data.get("documents") or []
            metadatas = data.get("metadatas") or []
            self._corpus = [
                (text, meta or {})
                for text, meta in zip(texts, metadatas)
                if isinstance(text, str) and text.strip()
            ]
            if not self._corpus:
                return
            tokenized = [self._tokenize(text) for text, _ in self._corpus]
            self._bm25 = BM25Okapi(tokenized)
        except Exception:
            # Sem corpus lexico utilizavel, o modo hibrido degrada para o vetor.
            self._corpus = []
            self._bm25 = None

    def _bm25_search(self, query: str, k: int) -> List[Tuple[Document, float]]:
        if self._bm25 is None or not self._corpus:
            return []
        try:
            scores = self._bm25.get_scores(self._tokenize(query))
        except Exception:
            return []
        order = sorted(range(len(self._corpus)), key=lambda i: scores[i], reverse=True)
        results: List[Tuple[Document, float]] = []
        for idx in order[:k]:
            score = float(scores[idx])
            if score <= 0:
                break
            text, metadata = self._corpus[idx]
            results.append((Document(page_content=text, metadata=dict(metadata)), score))
        return results

    def _buscar_vetor(self, query: str, k: int) -> List[Tuple[Document, float]]:
        """Chama a busca vetorial aceitando implementacoes com ou sem k."""
        try:
            return list(self.vector_search_fn(query, k) or [])  # type: ignore[call-arg]
        except TypeError:
            return list(self.vector_search_fn(query) or [])

    def search(
        self,
        query: str,
        mode: str = DEFAULT_MODE,
        k: Optional[int] = None,
    ) -> List[Tuple[Document, float]]:
        """Retorna pares (documento, score) ordenados pelo modo indicado."""
        k = k or self.top_k
        mode = mode if mode in VALID_MODES else DEFAULT_MODE

        if mode == "vector":
            return self._buscar_vetor(query, k)[:k]

        self._ensure_corpus()

        if mode == "bm25":
            return [
                (doc, normalizar_bm25(score))
                for doc, score in self._bm25_search(query, k)
            ]

        # modo hibrido: fusao RRF dos dois rankings
        vector_results = self._buscar_vetor(query, k)
        bm25_results = self._bm25_search(query, k * 2)

        if not bm25_results:
            # Sem corpus lexico (ou falha de carga): degrada para o vetor.
            return vector_results[:k]
        if not vector_results:
            return [
                (doc, normalizar_bm25(score))
                for doc, score in bm25_results[:k]
            ]

        dense_docs = {chunk_key(doc): (doc, score) for doc, score in vector_results}
        lex_docs = {chunk_key(doc): (doc, score) for doc, score in bm25_results}
        vec_keys = [chunk_key(doc) for doc, _ in vector_results]
        bm25_keys = [chunk_key(doc) for doc, _ in bm25_results]

        fused = rrf_fuse([vec_keys, bm25_keys], k=self.k_rrf)

        merged: List[Tuple[Document, float]] = []
        for key, _rrf_score in fused:
            if key in dense_docs:
                doc, dense_score = dense_docs[key]
                merged.append((doc, dense_score))
            elif key in lex_docs:
                doc, bm25_score = lex_docs[key]
                merged.append((doc, normalizar_bm25(bm25_score)))
        return merged[:k]
