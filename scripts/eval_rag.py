#!/usr/bin/env python3
"""Avaliacao automatica do RAG do Tutor IA: Criptomoedas e Tecnologia Blockchain.

Compara os modos de recuperacao definidos em RAG_RETRIEVER_MODE (``vector``,
``bm25`` e ``hybrid``) medindo, para cada caso do dataset:

- ``ttft_ms``: tempo ate o primeiro token (time to first token);
- ``total_ms``: tempo total da geracao;
- ``grounded``: ancoragem esperada (dataset) vs obtida;
- ``correct``: se a ancoragem obtida bate com a esperada.

Saidas gravadas em ``eval_results/``:

- ``results.csv``: uma linha por (modo, caso);
- ``summary.md``: resumo por modo e comparativo vetor vs hibrido, pronto
  para colar no capitulo de resultados do TCC.

Requisitos: Ollama em execucao com os modelos locais configurados.

Exemplos::

    venv/bin/python scripts/eval_rag.py
    venv/bin/python scripts/eval_rag.py --modes vector,hybrid --limit 5
    venv/bin/python scripts/eval_rag.py --dataset tests/eval_dataset.json
"""

import argparse
import csv
import json
import os
import statistics
import sys
import time
from typing import Dict, Optional
from datetime import datetime, timezone
from pathlib import Path

PROJETO_RAIZ = Path(__file__).resolve().parents[1]
if str(PROJETO_RAIZ) not in sys.path:
    sys.path.insert(0, str(PROJETO_RAIZ))

from src.infrastructure.hybrid_retriever import VALID_MODES  # noqa: E402
from src.infrastructure.rag_service import TutorRAGService  # noqa: E402

DATASET_PADRAO = PROJETO_RAIZ / "tests" / "eval_dataset.json"
DIR_SAIDA = PROJETO_RAIZ / "eval_results"


def carregar_dataset(caminho: Path) -> list:
    with open(caminho, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    casos = dados.get("cases", dados if isinstance(dados, list) else [])
    if not casos:
        raise ValueError(f"Dataset sem casos: {caminho}")
    return casos


def avaliar_modo(modo: str, casos: list) -> list:
    """Executa o RAG no modo indicado e coleta metricas por caso."""
    os.environ["RAG_RETRIEVER_MODE"] = modo
    service = TutorRAGService()

    linhas = []
    for caso in casos:
        pergunta = caso["question"]
        nivel = caso.get("level", "Iniciante")
        esperado = bool(caso.get("expected_grounded", True))

        ttft_ms = None
        grounded = None
        erro = None
        resposta_partes = []
        contexts = []
        inicio = time.perf_counter()
        try:
            for evento in service.stream_answer(pergunta=pergunta, nivel=nivel, mode="Explicativo"):
                if evento.get("type") == "meta":
                    grounded = bool(evento.get("grounded", False))
                    contexts = [
                        str(s.get("excerpt", "")).strip()
                        for s in (evento.get("sources") or [])
                        if str(s.get("excerpt", "")).strip()
                    ]
                elif evento.get("type") == "token":
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - inicio) * 1000
                    resposta_partes.append(str(evento.get("content", "")))
        except Exception as exc:  # registro e segue para o proximo caso
            erro = f"{exc.__class__.__name__}: {exc}"
        total_ms = (time.perf_counter() - inicio) * 1000
        answer = "".join(resposta_partes).strip()

        linhas.append({
            "mode": modo,
            "id": caso.get("id", ""),
            "category": caso.get("category", ""),
            "level": nivel,
            "question": pergunta,
            "expected_grounded": esperado,
            "grounded": grounded,
            "correct": grounded == esperado,
            "ttft_ms": round(ttft_ms, 1) if ttft_ms is not None else "",
            "total_ms": round(total_ms, 1),
            "answer": answer,
            "contexts": contexts,
            "faithfulness": "",
            "answer_relevancy": "",
            "error": erro or "",
        })
        situacao = "ok" if grounded == esperado else "ERRO"
        print(f"[{modo}] {caso.get('id', '?')}: grounded={grounded} esperado={esperado} ({situacao})")
    return linhas


def escrever_csv(linhas: list, caminho: Path) -> None:
    colunas = [
        "mode", "id", "category", "level", "question",
        "expected_grounded", "grounded", "correct",
        "ttft_ms", "total_ms", "faithfulness", "answer_relevancy", "contexts_count", "error",
    ]
    with open(caminho, "w", encoding="utf-8", newline="") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=colunas, extrasaction="ignore")
        writer.writeheader()
        for linha in linhas:
            row = dict(linha)
            contexts = row.get("contexts") or []
            row["contexts_count"] = len(contexts) if isinstance(contexts, list) else 0
            writer.writerow(row)


def _media_numerica(valores):
    nums = []
    for valor in valores:
        if valor is None or valor == "":
            continue
        try:
            nums.append(float(valor))
        except (TypeError, ValueError):
            continue
    return statistics.mean(nums) if nums else None


def agregar_ragas(linhas: list, modo: str) -> dict:
    """Agrega metricas Ragas (reference-free) por modo."""
    do_modo = [linha for linha in linhas if linha["mode"] == modo]
    faithfulness = _media_numerica([linha.get("faithfulness") for linha in do_modo])
    answer_relevancy = _media_numerica([linha.get("answer_relevancy") for linha in do_modo])
    avaliados = sum(
        1
        for linha in do_modo
        if linha.get("faithfulness") not in (None, "") or linha.get("answer_relevancy") not in (None, "")
    )
    return {
        "modo": modo,
        "faithfulness": faithfulness,
        "answer_relevancy": answer_relevancy,
        "avaliados": avaliados,
    }


def avaliar_ragas(linhas: list, modo: str, llm_model: Optional[str] = None, embedding_model: Optional[str] = None, base_url: Optional[str] = None) -> list:
    """Calcula Faithfulness e Answer Relevancy (reference-free) via Ragas.

    Requer ``ragas`` e ``datasets`` instalados (requirements-eval.txt) e um
    Ollama local em execucao. Retorna as proprias linhas com as metricas
    preenchidas (ou vazias quando nao avaliaveis).
    """
    do_modo = [linha for linha in linhas if linha["mode"] == modo]
    elegiveis = [
        linha for linha in do_modo
        if str(linha.get("answer", "")).strip()
    ]
    if not elegiveis:
        return linhas

    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import Faithfulness, AnswerRelevancy
        from ragas.llms import LangchainLLMWrapper
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from langchain_ollama import ChatOllama, OllamaEmbeddings
    except Exception as exc:
        print(f"[{modo}] Ragas indisponivel: {exc}")
        return linhas

    base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    llm_model = llm_model or os.getenv("LLM_MODEL", "llama3.1:8b")
    embedding_model = embedding_model or os.getenv("EMBEDDING_MODEL", "nomic-embed-text:latest")

    llm = LangchainLLMWrapper(ChatOllama(model=llm_model, temperature=0.0, base_url=base_url))
    embeddings = LangchainEmbeddingsWrapper(OllamaEmbeddings(model=embedding_model, base_url=base_url))
    metrics = [Faithfulness(), AnswerRelevancy()]

    # Faithfulness so faz sentido quando ha contextos recuperados (resposta ancorada).
    com_contexto = [l for l in elegiveis if l.get("grounded") and (l.get("contexts") or [])]
    sem_contexto = [l for l in elegiveis if l not in com_contexto]

    def _aplicar(dataset_rows, metricas, colunas):
        if not dataset_rows:
            return {}
        data = {k: [row[k] for row in dataset_rows] for k in colunas}
        ds = Dataset.from_dict(data)
        resultado = evaluate(dataset=ds, metrics=metricas, llm=llm, embeddings=embeddings)
        df = resultado.to_pandas()
        return df

    # Avalia faithfulness + relevancy nos casos com contexto.
    try:
        if com_contexto:
            rows = [
                {
                    "user_input": l["question"],
                    "response": l["answer"],
                    "retrieved_contexts": l.get("contexts") or [],
                }
                for l in com_contexto
            ]
            df = _aplicar(rows, metrics, ["user_input", "response", "retrieved_contexts"])
            for linha, (_, r) in zip(com_contexto, df.iterrows()):
                if "faithfulness" in r:
                    linha["faithfulness"] = round(float(r["faithfulness"]), 4) if r["faithfulness"] == r["faithfulness"] else ""
                if "answer_relevancy" in r:
                    linha["answer_relevancy"] = round(float(r["answer_relevancy"]), 4) if r["answer_relevancy"] == r["answer_relevancy"] else ""
    except Exception as exc:
        print(f"[{modo}] Falha ao calcular Ragas (com contexto): {exc}")

    # Para casos sem contexto (recusas/sem grounding), calcula apenas relevancy.
    try:
        if sem_contexto:
            rows = [
                {
                    "user_input": l["question"],
                    "response": l["answer"],
                    "retrieved_contexts": l.get("contexts") or [""],
                }
                for l in sem_contexto
            ]
            df = _aplicar(rows, [AnswerRelevancy()], ["user_input", "response", "retrieved_contexts"])
            for linha, (_, r) in zip(sem_contexto, df.iterrows()):
                if "answer_relevancy" in r:
                    linha["answer_relevancy"] = round(float(r["answer_relevancy"]), 4) if r["answer_relevancy"] == r["answer_relevancy"] else ""
    except Exception as exc:
        print(f"[{modo}] Falha ao calcular Answer Relevancy (sem contexto): {exc}")

    return linhas


def resumo_modo(linhas: list, modo: str) -> dict:
    do_modo = [linha for linha in linhas if linha["mode"] == modo]
    fora_escopo = [linha for linha in do_modo if not linha["expected_grounded"]]
    dentro_escopo = [linha for linha in do_modo if linha["expected_grounded"]]
    ttfts = [linha["ttft_ms"] for linha in do_modo if linha["ttft_ms"] != ""]
    totals = [linha["total_ms"] for linha in do_modo]

    recusa_acertos = [
        linha for linha in fora_escopo if linha["grounded"] is False
    ]
    ancoragem_acertos = [
        linha for linha in dentro_escopo if linha["grounded"] is True
    ]
    corretos = [linha for linha in do_modo if linha["correct"]]

    return {
        "modo": modo,
        "casos": len(do_modo),
        "acuracia": 100.0 * len(corretos) / len(do_modo) if do_modo else 0.0,
        "ancoragem": 100.0 * len(ancoragem_acertos) / len(dentro_escopo) if dentro_escopo else 0.0,
        "recusa": 100.0 * len(recusa_acertos) / len(fora_escopo) if fora_escopo else 0.0,
        "ttft_medio": statistics.mean(ttfts) if ttfts else 0.0,
        "ttft_mediano": statistics.median(ttfts) if ttfts else 0.0,
        "total_medio": statistics.mean(totals) if totals else 0.0,
        "erros": sum(1 for linha in do_modo if linha["error"]),
    }


def escrever_summary(linhas: list, modos: list, dataset: Path, caminho: Path) -> None:
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    resumos = [resumo_modo(linhas, modo) for modo in modos]
    ragas_resumos = [agregar_ragas(linhas, modo) for modo in modos]

    linhas_md = [
        "# Avaliacao automatica do RAG",
        "",
        f"- Dataset: `{dataset}` ({len({linha['id'] for linha in linhas})} casos)",
        f"- Gerado em: {agora}",
        f"- Modos avaliados: {', '.join(modos)}",
        "",
        "## Resultados por modo",
        "",
        "| Modo | Casos | Ancoragem esperada | Recusa fora do escopo | Acuracia geral | TTFT medio (ms) | TTFT mediano (ms) | Total medio (ms) | Erros |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for resumo in resumos:
        linhas_md.append(
            f"| {resumo['modo']} | {resumo['casos']} | {resumo['ancoragem']:.1f}% "
            f"| {resumo['recusa']:.1f}% | {resumo['acuracia']:.1f}% "
            f"| {resumo['ttft_medio']:.1f} | {resumo['ttft_mediano']:.1f} "
            f"| {resumo['total_medio']:.1f} | {resumo['erros']} |"
        )

    if any(r["avaliados"] > 0 for r in ragas_resumos):
        linhas_md += [
            "",
            "## Metricas Ragas (reference-free)",
            "",
            "| Modo | Casos avaliados | Faithfulness | Answer Relevancy |",
            "|---|---|---|---|",
        ]
        for resumo in ragas_resumos:
            faith = f"{resumo['faithfulness']:.4f}" if resumo["faithfulness"] is not None else "n/a"
            relev = f"{resumo['answer_relevancy']:.4f}" if resumo["answer_relevancy"] is not None else "n/a"
            linhas_md.append(
                f"| {resumo['modo']} | {resumo['avaliados']} | {faith} | {relev} |"
            )

    if len(resumos) >= 2:
        base, concorrente = resumos[0], resumos[1]
        linhas_md += [
            "",
            f"## Comparativo {base['modo']} vs {concorrente['modo']}",
            "",
            f"- Acuracia geral: {base['acuracia']:.1f}% vs {concorrente['acuracia']:.1f}% "
            f"(delta {concorrente['acuracia'] - base['acuracia']:+.1f} pontos percentuais)",
            f"- Recusa fora do escopo: {base['recusa']:.1f}% vs {concorrente['recusa']:.1f}%",
            f"- TTFT medio: {base['ttft_medio']:.1f} ms vs {concorrente['ttft_medio']:.1f} ms "
            f"(delta {concorrente['ttft_medio'] - base['ttft_medio']:+.1f} ms)",
            f"- Total medio: {base['total_medio']:.1f} ms vs {concorrente['total_medio']:.1f} ms",
        ]

        ids_por_modo: Dict[str, dict] = {}
        for linha in linhas:
            ids_por_modo.setdefault(linha["id"], {})[linha["mode"]] = linha["grounded"]
        conflitos = [
            caso_id for caso_id, por_modo in ids_por_modo.items()
            if len(set(por_modo.values())) > 1
        ]
        if conflitos:
            linhas_md += [
                "",
                "### Casos com resultado divergente entre modos",
                "",
            ]
            for caso_id in conflitos:
                por_modo = ids_por_modo[caso_id]
                detalhe = ", ".join(f"{m}={g}" for m, g in por_modo.items())
                pergunta = next(l["question"] for l in linhas if l["id"] == caso_id)
                linhas_md.append(f"- **{caso_id}** ({detalhe}): {pergunta}")

    linhas_md += [
        "",
        "## Como reproduzir",
        "",
        "```bash",
        "venv/bin/python scripts/eval_rag.py --modes " + ",".join(modos),
        "```",
        "",
    ]
    caminho.write_text("\n".join(linhas_md), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Avalia o RAG do Tutor IA por modo de recuperacao.")
    parser.add_argument(
        "--modes",
        default="vector,hybrid",
        help=f"Modos separados por virgula ({', '.join(VALID_MODES)}). Padrao: vector,hybrid",
    )
    parser.add_argument("--dataset", default=str(DATASET_PADRAO), help="Caminho do dataset JSON.")
    parser.add_argument("--out", default=str(DIR_SAIDA), help="Diretorio de saida.")
    parser.add_argument("--limit", type=int, default=None, help="Limita o numero de casos (depuracao).")
    parser.add_argument(
        "--ragas",
        action="store_true",
        help="Calcula metricas reference-free (Faithfulness e Answer Relevancy) via Ragas.",
    )
    parser.add_argument(
        "--ragas-max",
        type=int,
        default=None,
        help="Limita quantos casos por modo sao avaliados pelo Ragas (depuracao).",
    )
    args = parser.parse_args()

    modos = [modo.strip().lower() for modo in args.modes.split(",") if modo.strip()]
    invalidos = [modo for modo in modos if modo not in VALID_MODES]
    if invalidos:
        print(f"Modos invalidos ignorados: {', '.join(invalidos)}")
        modos = [modo for modo in modos if modo in VALID_MODES]
    if not modos:
        print("Nenhum modo valido informado.")
        return 1

    dataset = Path(args.dataset)
    casos = carregar_dataset(dataset)
    if args.limit:
        casos = casos[: args.limit]

    print(f"Dataset: {dataset} ({len(casos)} casos)")
    linhas = []
    for modo in modos:
        print(f"--- Avaliando modo: {modo} ---")
        linhas_modo = avaliar_modo(modo, casos)
        if args.ragas:
            linhas_ragas = linhas_modo
            if args.ragas_max:
                ids = {linha["id"] for linha in linhas_modo[: args.ragas_max]}
                linhas_ragas = [linha for linha in linhas_modo if linha["id"] in ids]
            print(f"[{modo}] Calculando metricas Ragas (reference-free)...")
            avaliar_ragas(linhas_ragas, modo)
        linhas.extend(linhas_modo)

    dir_saida = Path(args.out)
    dir_saida.mkdir(parents=True, exist_ok=True)
    csv_path = dir_saida / "results.csv"
    summary_path = dir_saida / "summary.md"
    escrever_csv(linhas, csv_path)
    escrever_summary(linhas, modos, dataset, summary_path)

    print(f"CSV: {csv_path}")
    print(f"Resumo: {summary_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
