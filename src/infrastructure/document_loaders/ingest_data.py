import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Dict

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

# --- CONFIGURACAO DE CAMINHOS ABSOLUTOS ---
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
DATA_PATH = BASE_DIR / "data"
CHROMA_PATH = BASE_DIR / "crypto_db"


def _derive_axis(pdf_path: Path) -> str:
    try:
        relative = pdf_path.relative_to(DATA_PATH)
        if len(relative.parts) > 1:
            return relative.parts[0]
    except Exception:
        pass
    return "desconhecido"


MANIFEST_PATH = DATA_PATH / "ingest_manifest.json"


def _collect_pdf_files(data_path: Path):
    return sorted([p for p in data_path.rglob("*.pdf") if p.is_file()])


def _relative_key(pdf_path: Path) -> str:
    try:
        return str(pdf_path.resolve().relative_to(DATA_PATH.resolve())).replace("\\", "/")
    except Exception:
        return pdf_path.name


def calcular_sha256(pdf_path: Path) -> str:
    digest = hashlib.sha256()
    with open(pdf_path, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def carregar_manifest(path: Path = MANIFEST_PATH) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def salvar_manifest(manifest: dict, path: Path = MANIFEST_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def coletar_estado_atual(pdf_files) -> dict:
    estado = {}
    for pdf_path in pdf_files:
        key = _relative_key(pdf_path)
        estado[key] = {
            "sha256": calcular_sha256(pdf_path),
            "source": str(pdf_path),
            "axis": _derive_axis(pdf_path),
        }
    return estado


def diff_manifest(atual: dict, anterior: dict) -> dict:
    atual_keys = set(atual)
    anterior_keys = set(anterior)
    novos = sorted(atual_keys - anterior_keys)
    removidos = sorted(anterior_keys - atual_keys)
    modificados = sorted(
        k for k in (atual_keys & anterior_keys)
        if atual.get(k, {}).get("sha256") != anterior.get(k, {}).get("sha256")
    )
    inalterados = sorted((atual_keys & anterior_keys) - set(modificados))
    return {
        "novos": novos,
        "modificados": modificados,
        "removidos": removidos,
        "inalterados": inalterados,
    }


def _remover_documentos_por_source(db, source: str) -> None:
    """Remove chunks antigos de um PDF (suporta API por where)."""
    if not source:
        return
    try:
        db.delete(where={"source": source})
        return
    except Exception:
        pass
    try:
        collection = getattr(db, "_collection", None)
        if collection is not None and hasattr(collection, "delete"):
            collection.delete(where={"source": source})
    except Exception:
        # Sem suporte a delete: deixa como esta; rebuild resolve.
        pass


def _load_documents(pdf_files):
    documentos = []
    arquivos_processados = []
    arquivos_ignorados = []

    for pdf_path in pdf_files:
        try:
            loader = PyPDFLoader(str(pdf_path))
            docs = loader.load()
            if not docs:
                arquivos_ignorados.append((pdf_path.name, "sem texto selecionavel"))
                continue

            axis = _derive_axis(pdf_path)
            for doc in docs:
                text = (doc.page_content or "").strip()
                if not text:
                    continue
                doc.page_content = text.encode("utf-8", "replace").decode("utf-8")
                metadata = dict(doc.metadata or {})
                metadata["source"] = str(pdf_path)
                metadata["file_name"] = pdf_path.name
                metadata["page"] = metadata.get("page")
                metadata["axis"] = axis
                doc.metadata = metadata
                documentos.append(doc)

            if any((d.page_content or "").strip() for d in docs):
                arquivos_processados.append((pdf_path.name, axis))
            else:
                arquivos_ignorados.append((pdf_path.name, "sem texto selecionavel"))
        except Exception as exc:
            arquivos_ignorados.append((pdf_path.name, f"erro ao ler: {exc}"))

    return documentos, arquivos_processados, arquivos_ignorados


def _splitar_documentos(documentos):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
        is_separator_regex=False,
    )
    chunks = text_splitter.split_documents(documentos)
    for chunk in chunks:
        chunk.page_content = (chunk.page_content or "").encode("utf-8", "replace").decode("utf-8")
        metadata = dict(chunk.metadata or {})
        if not metadata.get("axis"):
            source = metadata.get("source", "")
            metadata["axis"] = _derive_axis(Path(source)) if source else "desconhecido"
        chunk.metadata = metadata
    return chunks


def _indexar_chunks(db, chunks, embeddings):
    if db is None:
        return Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=str(CHROMA_PATH),
        )
    if chunks:
        db.add_documents(chunks)
    return db


def criar_banco_vetorial(rebuild: bool = False):
    print("--- Iniciando a Construcao da Base de Conhecimento ---")
    print(f"Buscando documentos na pasta: '{DATA_PATH}'...")

    manifest_anterior = carregar_manifest()
    bootstrap = (not rebuild) and CHROMA_PATH.exists() and not manifest_anterior
    if bootstrap:
        print("Manifesto de ingestao ausente: executando rebuild inicial para baseline consistente.")
        rebuild = True

    if rebuild and CHROMA_PATH.exists():
        print(f"Rebuild ativado: removendo base vetorial existente em '{CHROMA_PATH}'...")
        shutil.rmtree(CHROMA_PATH)
    if rebuild and MANIFEST_PATH.exists():
        MANIFEST_PATH.unlink()

    pdf_files = _collect_pdf_files(DATA_PATH)
    if not pdf_files:
        print(f"Nenhum PDF encontrado na pasta '{DATA_PATH}'.")
        if rebuild or manifest_anterior:
            salvar_manifest({}, MANIFEST_PATH)
        return

    estado_atual = coletar_estado_atual(pdf_files)
    if rebuild:
        delta = {
            "novos": sorted(estado_atual.keys()),
            "modificados": [],
            "removidos": [],
            "inalterados": [],
        }
        manifest_anterior = {}
    else:
        delta = diff_manifest(estado_atual, manifest_anterior)

    para_processar = delta["novos"] + delta["modificados"]
    print(f"Novos: {len(delta['novos'])} | Modificados: {len(delta['modificados'])} | Removidos: {len(delta['removidos'])} | Inalterados: {len(delta['inalterados'])}")

    embeddings = OllamaEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "nomic-embed-text:latest"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    db = None
    if CHROMA_PATH.exists():
        db = Chroma(persist_directory=str(CHROMA_PATH), embedding_function=embeddings)

    # Remove do indice arquivos removidos ou modificados (antes de reindexar).
    for key in delta["removidos"] + delta["modificados"]:
        entrada = manifest_anterior.get(key, {})
        source = entrada.get("source") or str(DATA_PATH / key)
        if db is not None:
            _remover_documentos_por_source(db, source)

    manifest_novo = {k: v for k, v in manifest_anterior.items() if k in set(delta["inalterados"])}

    arquivos_processados = []
    arquivos_ignorados = []
    total_chunks = 0
    chunks_por_eixo: Dict[str, int] = {}

    for key in para_processar:
        info = estado_atual[key]
        pdf_path = Path(info["source"])
        documentos, processados, ignorados = _load_documents([pdf_path])
        arquivos_ignorados.extend(ignorados)

        if not documentos:
            # Mantem entrada anterior se existia; evita perder baseline em falha pontual.
            if key in manifest_anterior:
                manifest_novo[key] = manifest_anterior[key]
            continue

        chunks = _splitar_documentos(documentos)
        if not chunks:
            if key in manifest_anterior:
                manifest_novo[key] = manifest_anterior[key]
            continue

        db = _indexar_chunks(db, chunks, embeddings)
        total_chunks += len(chunks)
        for chunk in chunks:
            axis = (chunk.metadata or {}).get("axis", "desconhecido")
            chunks_por_eixo[axis] = chunks_por_eixo.get(axis, 0) + 1
        arquivos_processados.extend(processados)
        manifest_novo[key] = {
            "sha256": info["sha256"],
            "source": info["source"],
            "axis": info["axis"],
            "chunks": len(chunks),
        }

    # Se nada mudou e base já existe, não reindexa.
    if not para_processar and not delta["removidos"] and CHROMA_PATH.exists():
        print("Nenhuma alteracao detectada. Base vetorial ja esta atualizada.")
        salvar_manifest(manifest_anterior or {k: {**estado_atual[k], "chunks": manifest_anterior.get(k, {}).get("chunks", 0)} for k in estado_atual}, MANIFEST_PATH)
        return

    # Base ausente mas manifest existe: reconstroi para garantir consistencia.
    if not CHROMA_PATH.exists() and manifest_anterior and not rebuild:
        print("Base vetorial ausente: reindexando arquivos para reconstruir a base.")
        rebuild = True
        delta = {
            "novos": sorted(estado_atual.keys()),
            "modificados": [],
            "removidos": [],
            "inalterados": [],
        }
        para_processar = delta["novos"]
        manifest_novo = {}
        arquivos_processados = []
        arquivos_ignorados = []
        total_chunks = 0
        chunks_por_eixo = {}


    salvar_manifest(manifest_novo, MANIFEST_PATH)

    print("\nResumo da ingestao:")
    print(f"- Arquivos processados: {len(arquivos_processados)}")
    for nome, axis in arquivos_processados:
        print(f"  - {nome} (eixo: {axis})")
    print(f"- Arquivos ignorados: {len(arquivos_ignorados)}")
    for nome, motivo in arquivos_ignorados:
        print(f"  - {nome}: {motivo}")
    print(f"- Arquivos removidos do indice: {len(delta['removidos'])}")
    print(f"- Arquivos inalterados: {len(delta['inalterados'])}")
    print("- Chunks indexados nesta execucao por eixo:")
    for axis, total in sorted(chunks_por_eixo.items()):
        print(f"  - {axis}: {total}")
    print(f"- Total de chunks indexados nesta execucao: {total_chunks}")
    print(f"- Manifesto salvo em: '{MANIFEST_PATH}'")
    print(f"- Base vetorial persistida em: '{CHROMA_PATH}'")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingestao de PDFs para o ChromaDB do Tutor Crypto AI")
    parser.add_argument("--rebuild", action="store_true", help="Reconstroi a base vetorial do zero")
    args = parser.parse_args()

    os.makedirs(DATA_PATH, exist_ok=True)
    criar_banco_vetorial(rebuild=args.rebuild)
