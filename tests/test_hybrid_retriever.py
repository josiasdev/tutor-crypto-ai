"""Testes da Etapa 3: busca hibrida (BM25 + vetorial) com fusao RRF."""

from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from src.infrastructure.hybrid_retriever import (
    HybridRetriever,
    ler_modo_recuperacao,
    normalizar_bm25,
    rrf_fuse,
)
from src.infrastructure.rag_service import TutorRAGService


class FakeVectorstore:
    """Substituto leve do ChromaDB que expoe apenas get()."""

    def __init__(self, texts, metadatas=None):
        self.texts = texts
        self.metadatas = metadatas or [{"source": f"data/01_Tecnologia_Blockchain/doc{i}.pdf", "page": i}
                                       for i in range(len(texts))]
        self.get_calls = 0

    def get(self, include=None):
        self.get_calls += 1
        return {"documents": list(self.texts), "metadatas": list(self.metadatas)}


def _doc(texto, page=0):
    return Document(
        page_content=texto,
        metadata={"source": "data/01_Tecnologia_Blockchain/x.pdf", "page": page},
    )


class TestRRF:
    def test_formula_e_ordem(self):
        rankings = [["a", "b", "c"], ["c", "a", "d"]]

        fused = rrf_fuse(rankings, k=60)

        scores = dict(fused)
        assert scores["a"] == 1 / 61 + 1 / 62
        assert scores["c"] == 1 / 63 + 1 / 61
        assert fused[0][0] == "a"
        assert fused[0][1] > fused[-1][1]

    def test_item_em_duas_listas_vence_item_de_uma_lista(self):
        fused = rrf_fuse([["x", "y"], ["x"]], k=60)

        assert fused[0][0] == "x"
        assert fused[0][1] == 1 / 61 + 1 / 61

    def test_listas_vazias(self):
        assert rrf_fuse([], k=60) == []
        assert rrf_fuse([[], []], k=60) == []


class TestNormalizacaoBM25:
    def test_limites(self):
        assert normalizar_bm25(0.0) == 0.0
        assert normalizar_bm25(1.0) == 0.5
        assert normalizar_bm25(3.0) == 0.75
        assert normalizar_bm25(-2.0) == 0.0
        assert 0.0 <= normalizar_bm25(12.5) < 1.0


class TestModoAmbiente:
    def test_padrao_hybrid(self, monkeypatch):
        monkeypatch.delenv("RAG_RETRIEVER_MODE", raising=False)
        assert ler_modo_recuperacao() == "hybrid"

    def test_modos_validos(self, monkeypatch):
        monkeypatch.setenv("RAG_RETRIEVER_MODE", "bm25")
        assert ler_modo_recuperacao() == "bm25"
        monkeypatch.setenv("RAG_RETRIEVER_MODE", "vector")
        assert ler_modo_recuperacao() == "vector"

    def test_valor_invalido_cai_no_padrao(self, monkeypatch):
        monkeypatch.setenv("RAG_RETRIEVER_MODE", "banana")
        assert ler_modo_recuperacao() == "hybrid"


class TestHybridRetriever:
    def test_modo_vector_nao_carrega_corpus_lexico(self):
        store = FakeVectorstore(["bitcoin usa prova de trabalho"])
        vector_fn = MagicMock(return_value=[(_doc("bitcoin usa prova de trabalho"), 0.9)])
        retriever = HybridRetriever(vectorstore=store, vector_search_fn=vector_fn, top_k=3)

        resultados = retriever.search("bitcoin", mode="vector")

        assert len(resultados) == 1
        assert resultados[0][1] == 0.9
        vector_fn.assert_called_once_with("bitcoin", 3)
        assert store.get_calls == 0

    def test_modo_bm25_ordena_por_relevancia_lexica(self):
        store = FakeVectorstore([
            "ethereum usa modelo de contas com saldo global",
            "bitcoin organiza transacoes em entradas e saidas",
            "material de preenchimento sem termos da consulta",
        ])
        vector_fn = MagicMock(return_value=[])
        retriever = HybridRetriever(vectorstore=store, vector_search_fn=vector_fn, top_k=2)

        resultados = retriever.search("ethereum transacoes bitcoin", mode="bm25")

        assert len(resultados) == 2
        assert "bitcoin" in resultados[0][0].page_content
        assert resultados[0][1] > resultados[1][1]
        for _doc_result, score in resultados:
            assert 0.0 < score <= 1.0

    def test_modo_hibrido_funde_e_preserva_score_denso(self):
        store = FakeVectorstore([
            "bitcoin usa prova de trabalho",
            "conteudo sem relacao com a consulta",
            "carteira guarda a chave privada",
        ])
        dense = [(_doc("bitcoin usa prova de trabalho", page=0), 0.9)]
        vector_fn = MagicMock(return_value=dense)
        retriever = HybridRetriever(vectorstore=store, vector_search_fn=vector_fn, top_k=3)

        resultados = retriever.search("bitcoin carteira chave", mode="hybrid")

        conteudos = [d.page_content for d, _ in resultados]
        assert conteudos[0] == "bitcoin usa prova de trabalho"
        assert resultados[0][1] == 0.9  # score denso preservado
        # Item recuperado apenas pelo BM25 entra com score normalizado.
        apenas_bm25 = [s for d, s in resultados if "carteira" in d.page_content]
        assert apenas_bm25 and 0.0 < apenas_bm25[0] <= 1.0
        assert len(resultados) <= 3

    def test_hibrido_sem_corpus_lexico_degrada_para_vetor(self):
        store = FakeVectorstore([])
        dense = [(_doc("bitcoin usa prova de trabalho"), 0.7)]
        vector_fn = MagicMock(return_value=dense)
        retriever = HybridRetriever(vectorstore=store, vector_search_fn=vector_fn, top_k=3)

        resultados = retriever.search("bitcoin", mode="hybrid")

        assert len(resultados) == 1
        assert resultados[0][1] == 0.7

    def test_hibrido_quando_get_retorna_algo_inesperado(self):
        store = MagicMock()
        store.get.return_value = "não é dict"
        dense = [(_doc("bitcoin"), 0.5)]
        retriever = HybridRetriever(vectorstore=store, vector_search_fn=MagicMock(return_value=dense))

        resultados = retriever.search("bitcoin", mode="hybrid")

        assert len(resultados) == 1
        assert resultados[0][1] == 0.5

    def test_vector_search_fn_pode_receber_k(self):
        store = FakeVectorstore([])
        dense = [(_doc("bitcoin usa prova de trabalho"), 0.7)]

        def vector_fn(query, k):
            assert k == 5
            return dense

        retriever = HybridRetriever(vectorstore=store, vector_search_fn=vector_fn, top_k=3)

        resultados = retriever.search("bitcoin", mode="vector", k=5)

        assert resultados == dense


class TestIntegracaoRagService:
    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_modo_lido_da_variavel_de_ambiente(self, mock_chat_ollama, mock_chroma, mock_embeddings, monkeypatch):
        mock_chroma.return_value.as_retriever.return_value = MagicMock()
        monkeypatch.setenv("RAG_RETRIEVER_MODE", "vector")

        service = TutorRAGService(chroma_path="fake_crypto_db")

        assert service.retriever_mode == "vector"
        assert service.hybrid_retriever is not None

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_modo_vector_usa_somente_busca_densa(self, mock_chat_ollama, mock_chroma, mock_embeddings, monkeypatch):
        mock_vectorstore = MagicMock()
        mock_chroma.return_value = mock_vectorstore
        mock_vectorstore.as_retriever.return_value = MagicMock()
        doc = _doc("bloco encadeia o hash anterior", page=2)
        mock_vectorstore.similarity_search_with_relevance_scores.return_value = [(doc, 0.8)]
        monkeypatch.setenv("RAG_RETRIEVER_MODE", "vector")

        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.score_threshold = 0.25

        resultados = service._recuperar("como blocos se encadeiam")

        assert resultados == [(doc, 0.8)]
        mock_vectorstore.similarity_search_with_relevance_scores.assert_called_once()
        mock_vectorstore.get.assert_not_called()
