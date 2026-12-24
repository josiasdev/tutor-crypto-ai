from unittest.mock import MagicMock, patch
from langchain_core.documents import Document

from src.infrastructure.rag_service import formatar_docs, TutorRAGService, REFUSAL_MESSAGE


class TestRAGServiceUnit:
    """Testes unitarios para o servico RAG."""

    def test_formatar_docs(self):
        doc1 = Document(page_content="Primeiro fragmento sobre PoW.")
        doc2 = Document(page_content="Segundo fragmento sobre PoS.")
        resultado = formatar_docs([doc1, doc2])

        assert "Primeiro fragmento sobre PoW." in resultado
        assert "Segundo fragmento sobre PoS." in resultado
        assert "\n\n" in resultado

    def test_formatar_docs_empty(self):
        resultado = formatar_docs([])
        assert resultado == ""

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_tutor_rag_service_initialization(
        self, mock_chat_ollama, mock_chroma, mock_embeddings
    ):
        mock_retriever = MagicMock()
        mock_chroma.return_value.as_retriever.return_value = mock_retriever

        service = TutorRAGService(chroma_path="fake_crypto_db")

        assert service.chroma_path == "fake_crypto_db"
        assert hasattr(service, "rag_chain")
        assert hasattr(service, "gerar_resposta_com_fontes")
        assert service.top_k == 3
        assert service.retrieval_k == 12
        mock_embeddings.assert_called_once()
        mock_chroma.assert_called_once()
        mock_chroma.return_value.as_retriever.assert_called_once_with(
            search_kwargs={"k": 12}
        )

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_gerar_resposta_retorna_texto_compativel(
        self, mock_chat_ollama, mock_chroma, mock_embeddings
    ):
        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.gerar_resposta_com_fontes = MagicMock(return_value={
            "answer": "Explicacao adaptada do tutor.",
            "sources": [{"file": "a.pdf", "page": 1, "axis": "01_Tecnologia_Blockchain", "score": 0.9}],
            "grounded": True,
        })

        resposta = service.gerar_resposta(pergunta="O que e consenso?", nivel="Iniciante")

        assert resposta == "Explicacao adaptada do tutor."
        service.gerar_resposta_com_fontes.assert_called_once_with(
            pergunta="O que e consenso?",
            nivel="Iniciante",
            mode="Explicativo",
        )

    @patch("src.infrastructure.rag_service.OllamaEmbeddings")
    @patch("src.infrastructure.rag_service.Chroma")
    @patch("src.infrastructure.rag_service.ChatOllama")
    def test_recusa_deterministica_quando_score_abaixo_do_limiar(
        self, mock_chat_ollama, mock_chroma, mock_embeddings
    ):
        mock_vectorstore = MagicMock()
        mock_chroma.return_value = mock_vectorstore
        mock_vectorstore.as_retriever.return_value = MagicMock()
        # Retorna chunks com score baixo (abaixo do limiar default 0.25)
        doc = Document(page_content="Conteudo pouco relevante", metadata={"source": "data/01_Tecnologia_Blockchain/x.pdf", "page": 0})
        mock_vectorstore.similarity_search_with_relevance_scores.return_value = [(doc, 0.05)]

        service = TutorRAGService(chroma_path="fake_crypto_db")
        service.score_threshold = 0.25

        result = service.gerar_resposta_com_fontes(
            pergunta="Qual a diferenca entre UTXO e modelo de contas?",
            nivel="Iniciante",
            mode="Explicativo",
        )

        assert result["grounded"] is False
        assert result["sources"] == []
        assert "Nao encontrei suporte suficiente" in result["answer"]
        # Nao deve chamar LLM quando nao ha contexto relevante
        mock_chat_ollama.return_value.invoke.assert_not_called()
