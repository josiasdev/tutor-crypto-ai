from langchain_core.documents import Document

from src.infrastructure.reranker_service import FlashRankReranker


def _docs():
    return [
        (Document(page_content="bitcoin e prova de trabalho", metadata={"source": "a.pdf"}), 0.90),
        (Document(page_content="ethereum e contratos inteligentes", metadata={"source": "b.pdf"}), 0.80),
        (Document(page_content="taxas e mempool", metadata={"source": "c.pdf"}), 0.70),
    ]


class _FakeRanker:
    def __init__(self, resultado):
        self.resultado = resultado
        self.chamadas = []

    def rerank(self, request):
        self.chamadas.append(request)
        return self.resultado


class TestFlashRankReranker:
    def test_reordena_e_limita_top_n_preservando_score_denso(self):
        reranker = FlashRankReranker(enabled=True)
        reranker._ranker = _FakeRanker(
            [
                {"id": 2, "score": 0.99},
                {"id": 0, "score": 0.50},
                {"id": 1, "score": 0.10},
            ]
        )

        resultado = reranker.rerank("pergunta", _docs(), top_n=2)

        assert len(resultado) == 2
        assert resultado[0][0].page_content == "taxas e mempool"
        assert resultado[0][1] == 0.70  # score denso original preservado
        assert resultado[1][0].page_content == "bitcoin e prova de trabalho"
        assert resultado[1][1] == 0.90

    def test_desabilitado_mantem_ordem_original(self):
        reranker = FlashRankReranker(enabled=False)
        reranker._ranker = _FakeRanker([{"id": 2, "score": 0.99}])

        resultado = reranker.rerank("pergunta", _docs(), top_n=2)

        assert [doc.page_content for doc, _ in resultado] == [
            "bitcoin e prova de trabalho",
            "ethereum e contratos inteligentes",
        ]
        assert reranker._ranker.chamadas == []

    def test_fallback_em_erro(self):
        class _ErroRanker:
            def rerank(self, request):
                raise RuntimeError("falha")

        reranker = FlashRankReranker(enabled=True)
        reranker._ranker = _ErroRanker()

        resultado = reranker.rerank("pergunta", _docs(), top_n=2)

        assert [doc.page_content for doc, _ in resultado] == [
            "bitcoin e prova de trabalho",
            "ethereum e contratos inteligentes",
        ]

    def test_lista_vazia_ou_top_n_invalido(self):
        reranker = FlashRankReranker(enabled=True)
        assert reranker.rerank("pergunta", [], top_n=3) == []
        assert reranker.rerank("pergunta", _docs(), top_n=0) == []
