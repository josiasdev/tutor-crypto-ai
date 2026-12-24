"""Reranking neural leve em CPU (FlashRank/ONNX) para os candidatos do RAG.

Reordena os candidatos recuperados antes de montar o contexto enviado ao LLM.
Usa ONNX Runtime via FlashRank (sem PyTorch/Transformers), adequado para CPU e
ambientes com pouca memoria. Em falha ou quando desabilitado, devolve os
candidatos na ordem original (fallback seguro).
"""

from __future__ import annotations

import os
from typing import Any, List, Optional, Tuple

from langchain_core.documents import Document

DEFAULT_RERANK_MODEL = "ms-marco-TinyBERT-L-2-v2"


def _env_bool(name: str, default: bool) -> bool:
    valor = os.getenv(name)
    if valor is None:
        return default
    return valor.strip().lower() in ("1", "true", "yes", "on")


class FlashRankReranker:
    def __init__(
        self,
        enabled: Optional[bool] = None,
        model_name: Optional[str] = None,
        cache_dir: Optional[str] = None,
    ):
        self.enabled = _env_bool("RAG_RERANK_ENABLED", True) if enabled is None else enabled
        self.model_name = model_name or os.getenv("RAG_RERANK_MODEL", DEFAULT_RERANK_MODEL)
        self.cache_dir = cache_dir or os.getenv("RAG_RERANK_CACHE_DIR") or None
        self._ranker: Any = None

    def _get_ranker(self):
        if self._ranker is None:
            from flashrank import Ranker  # import lazy: nao quebra quando desabilitado

            kwargs = {"model_name": self.model_name}
            if self.cache_dir:
                kwargs["cache_dir"] = self.cache_dir
            self._ranker = Ranker(**kwargs)
        return self._ranker

    def rerank(
        self,
        query: str,
        docs_scores: List[Tuple[Document, float]],
        top_n: int,
    ) -> List[Tuple[Document, float]]:
        """Reordena candidatos por relevancia e devolve os top_n.

        Preserva o score denso original (segundo item da tupla) para que o
        limiar de ancoragem (RAG_SCORE_THRESHOLD) continue comparavel.
        """
        if not docs_scores or top_n <= 0:
            return []
        if not self.enabled:
            return list(docs_scores[:top_n])

        try:
            from flashrank import RerankRequest

            passages = [
                {"id": idx, "text": doc.page_content or "", "meta": {"dense_score": score}}
                for idx, (doc, score) in enumerate(docs_scores)
            ]
            request = RerankRequest(query=query, passages=passages)
            resultados = self._get_ranker().rerank(request) or []
            ordenados: List[Tuple[Document, float]] = []
            vistos = set()
            for item in resultados:
                idx = item.get("id")
                if not isinstance(idx, int) or idx < 0 or idx >= len(docs_scores) or idx in vistos:
                    continue
                vistos.add(idx)
                doc, dense_score = docs_scores[idx]
                ordenados.append((doc, dense_score))
                if len(ordenados) >= top_n:
                    break
            # Completa com candidatos restantes na ordem original, se necessario.
            if len(ordenados) < top_n:
                for idx, pair in enumerate(docs_scores):
                    if idx in vistos:
                        continue
                    ordenados.append(pair)
                    if len(ordenados) >= top_n:
                        break
            return ordenados
        except Exception:
            # Falha no reranker nao deve impedir a resposta.
            return list(docs_scores[:top_n])
