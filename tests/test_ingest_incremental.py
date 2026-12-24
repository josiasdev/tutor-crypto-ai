import json
from pathlib import Path

from src.infrastructure.document_loaders.ingest_data import (
    _relative_key,
    calcular_sha256,
    carregar_manifest,
    coletar_estado_atual,
    diff_manifest,
    salvar_manifest,
)


def test_calcular_sha256_e_deterministico(tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"conteudo")
    h1 = calcular_sha256(pdf)
    h2 = calcular_sha256(pdf)
    assert h1 == h2
    assert len(h1) == 64


def test_diff_manifest_detecta_novo_modificado_removido(tmp_path):
    anterior = {
        "a.pdf": {"sha256": "1"},
        "b.pdf": {"sha256": "2"},
        "c.pdf": {"sha256": "3"},
    }
    atual = {
        "a.pdf": {"sha256": "1"},      # inalterado
        "b.pdf": {"sha256": "222"},    # modificado
        "d.pdf": {"sha256": "4"},      # novo
    }

    delta = diff_manifest(atual, anterior)

    assert delta["inalterados"] == ["a.pdf"]
    assert delta["modificados"] == ["b.pdf"]
    assert delta["novos"] == ["d.pdf"]
    assert delta["removidos"] == ["c.pdf"]


def test_manifest_salvar_e_carregar(tmp_path):
    path = tmp_path / "manifest.json"
    manifest = {"x.pdf": {"sha256": "abc", "source": "/tmp/x.pdf"}}

    salvar_manifest(manifest, path)
    carregado = carregar_manifest(path)

    assert carregado == manifest
    salvo = json.loads(path.read_text(encoding="utf-8"))
    assert "x.pdf" in salvo


def test_carregar_manifest_inexistente_ou_invalido(tmp_path):
    assert carregar_manifest(tmp_path / "nope.json") == {}
    invalido = tmp_path / "bad.json"
    invalido.write_text("{nao-json", encoding="utf-8")
    assert carregar_manifest(invalido) == {}


def test_coletar_estado_atual_usa_relpath_e_hash(tmp_path, monkeypatch):
    # simula DATA_PATH para gerar chave relativa
    import src.infrastructure.document_loaders.ingest_data as ingest

    data = tmp_path / "data"
    eixo = data / "01_Tecnologia_Blockchain"
    eixo.mkdir(parents=True)
    pdf = eixo / "a.pdf"
    pdf.write_bytes(b"pdf")
    monkeypatch.setattr(ingest, "DATA_PATH", data)

    estado = ingest.coletar_estado_atual([pdf])

    chave = "01_Tecnologia_Blockchain/a.pdf"
    assert chave in estado
    assert estado[chave]["sha256"] == calcular_sha256(pdf)
    assert estado[chave]["axis"] == "01_Tecnologia_Blockchain"


def test_remocao_chama_delete_por_source(monkeypatch, tmp_path):
    import src.infrastructure.document_loaders.ingest_data as ingest

    chamadas = []

    class FakeDB:
        def delete(self, where=None):
            chamadas.append(where)

    monkeypatch.setattr(ingest, "DATA_PATH", tmp_path / "data")
    db = FakeDB()
    ingest._remover_documentos_por_source(db, "/tmp/data/eixo/a.pdf")

    assert chamadas == [{"source": "/tmp/data/eixo/a.pdf"}]


def test_cenario_pre_piloto_adiciona_modifica_remove(tmp_path):
    # estado anterior: a.pdf, b.pdf
    anterior = {
        "eixo/a.pdf": {"sha256": "hash-a", "source": "/tmp/a.pdf", "axis": "eixo"},
        "eixo/b.pdf": {"sha256": "hash-b", "source": "/tmp/b.pdf", "axis": "eixo"},
    }
    # estado atual: a.pdf modificado, b.pdf removido, c.pdf novo
    atual = {
        "eixo/a.pdf": {"sha256": "hash-a2", "source": "/tmp/a.pdf", "axis": "eixo"},
        "eixo/c.pdf": {"sha256": "hash-c", "source": "/tmp/c.pdf", "axis": "eixo"},
    }

    delta = diff_manifest(atual, anterior)

    assert delta["novos"] == ["eixo/c.pdf"]
    assert delta["modificados"] == ["eixo/a.pdf"]
    assert delta["removidos"] == ["eixo/b.pdf"]
    assert delta["inalterados"] == []
