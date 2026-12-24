"""Testes do dataset e das funcoes puras do script de avaliacao do RAG."""

import json
import re
from pathlib import Path

from scripts.eval_rag import (
    agregar_ragas,
    carregar_dataset,
    escrever_csv,
    escrever_summary,
    resumo_modo,
)

DATASET = Path("tests/eval_dataset.json")


class TestEvalDataset:
    def test_carrega_e_tem_casos_base_e_variados(self):
        casos = carregar_dataset(DATASET)

        ids = [caso["id"] for caso in casos]
        for ct in ["CT-01", "CT-02", "CT-03", "CT-04", "CT-05", "CT-06"]:
            assert ct in ids
        # 6 casos base + 10 a 14 variados.
        assert 16 <= len(casos) <= 20

    def test_campos_obrigatorios(self):
        for caso in carregar_dataset(DATASET):
            assert caso["question"].strip()
            assert caso["level"] in ("Iniciante", "Avançado")
            assert isinstance(caso["expected_grounded"], bool)
            assert caso["category"] in (
                "blockchain", "criptomoedas", "fora_do_escopo"
            )

    def test_cobertura_dos_eixos_e_recusas(self):
        casos = carregar_dataset(DATASET)
        categorias = {caso["category"] for caso in casos}
        assert categorias == {"blockchain", "criptomoedas", "fora_do_escopo"}
        recusas = [caso for caso in casos if not caso["expected_grounded"]]
        assert len(recusas) >= 4

    def test_textos_sem_web3_emoji_ou_travessao(self):
        dados = DATASET.read_text(encoding="utf-8")
        assert "Web3" not in dados
        assert "—" not in dados
        assert not re.search(r"[\U0001F300-\U0001FAFF]", dados)


class TestSaidaDoScript:
    def _linhas_sinteticas(self):
        return [
            {"mode": "vector", "id": "CT-01", "category": "blockchain", "level": "Iniciante",
             "question": "O que e blockchain?", "expected_grounded": True, "grounded": True,
             "correct": True, "ttft_ms": 400.0, "total_ms": 2100.0, "error": ""},
            {"mode": "vector", "id": "CT-05", "category": "fora_do_escopo", "level": "Iniciante",
             "question": "Qual o preco?", "expected_grounded": False, "grounded": False,
             "correct": True, "ttft_ms": 150.0, "total_ms": 600.0, "error": ""},
            {"mode": "hybrid", "id": "CT-01", "category": "blockchain", "level": "Iniciante",
             "question": "O que e blockchain?", "expected_grounded": True, "grounded": True,
             "correct": True, "ttft_ms": 500.0, "total_ms": 2300.0, "error": ""},
            {"mode": "hybrid", "id": "CT-05", "category": "fora_do_escopo", "level": "Iniciante",
             "question": "Qual o preco?", "expected_grounded": False, "grounded": True,
             "correct": False, "ttft_ms": 200.0, "total_ms": 700.0, "error": ""},
        ]

    def test_resumo_modo_calcula_metricas(self):
        resumo = resumo_modo(self._linhas_sinteticas(), "vector")

        assert resumo["casos"] == 2
        assert resumo["acuracia"] == 100.0
        assert resumo["ancoragem"] == 100.0
        assert resumo["recusa"] == 100.0
        assert resumo["ttft_medio"] == 275.0
        assert resumo["erros"] == 0

    def test_resumo_modo_com_recusa_falhada(self):
        resumo = resumo_modo(self._linhas_sinteticas(), "hybrid")

        assert resumo["acuracia"] == 50.0
        assert resumo["recusa"] == 0.0

    def test_escrever_csv_e_summary(self, tmp_path):
        linhas = self._linhas_sinteticas()
        csv_path = tmp_path / "results.csv"
        summary_path = tmp_path / "summary.md"

        escrever_csv(linhas, csv_path)
        escrever_summary(linhas, ["vector", "hybrid"], DATASET, summary_path)

        conteudo_csv = csv_path.read_text(encoding="utf-8")
        assert "mode,id,category" in conteudo_csv
        assert conteudo_csv.count("\n") == 5  # cabecalho + 4 linhas

        conteudo_md = summary_path.read_text(encoding="utf-8")
        assert "# Avaliacao automatica do RAG" in conteudo_md
        assert "| vector |" in conteudo_md
        assert "| hybrid |" in conteudo_md
        assert "Comparativo vector vs hybrid" in conteudo_md
        assert "CT-05" in conteudo_md  # caso divergente listado

    def test_agregar_ragas_ignora_valores_vazios(self):
        linhas = self._linhas_sinteticas()
        # sem metricas preenchidas
        resumo = agregar_ragas(linhas, "vector")
        assert resumo["avaliados"] == 0
        assert resumo["faithfulness"] is None
        assert resumo["answer_relevancy"] is None

        linhas[0]["faithfulness"] = 0.8
        linhas[0]["answer_relevancy"] = 0.6
        linhas[1]["answer_relevancy"] = 0.4
        resumo = agregar_ragas(linhas, "vector")
        assert resumo["avaliados"] == 2
        assert resumo["faithfulness"] == 0.8
        assert resumo["answer_relevancy"] == 0.5

    def test_csv_e_summary_com_metricas_ragas(self, tmp_path):
        linhas = self._linhas_sinteticas()
        linhas[0]["faithfulness"] = 0.9
        linhas[0]["answer_relevancy"] = 0.7
        csv_path = tmp_path / "results.csv"
        summary_path = tmp_path / "summary.md"

        escrever_csv(linhas, csv_path)
        escrever_summary(linhas, ["vector"], DATASET, summary_path)

        csv_txt = csv_path.read_text(encoding="utf-8")
        assert "faithfulness" in csv_txt.splitlines()[0]
        assert "answer_relevancy" in csv_txt.splitlines()[0]

        md = summary_path.read_text(encoding="utf-8")
        assert "Metricas Ragas (reference-free)" in md
        assert "Faithfulness" in md
