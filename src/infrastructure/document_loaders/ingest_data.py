import argparse
import os
import shutil
from pathlib import Path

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


def _collect_pdf_files(data_path: Path):
    return sorted([p for p in data_path.rglob("*.pdf") if p.is_file()])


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


def criar_banco_vetorial(rebuild: bool = False):
    print("--- Iniciando a Construcao da Base de Conhecimento ---")
    print(f"Buscando documentos na pasta: '{DATA_PATH}'...")

    if rebuild and CHROMA_PATH.exists():
        print(f"Rebuild ativado: removendo base vetorial existente em '{CHROMA_PATH}'...")
        shutil.rmtree(CHROMA_PATH)

    pdf_files = _collect_pdf_files(DATA_PATH)
    if not pdf_files:
        print(f"Nenhum PDF encontrado na pasta '{DATA_PATH}'.")
        return

    documentos, arquivos_processados, arquivos_ignorados = _load_documents(pdf_files)

    if not documentos:
        print("Nenhum conteudo valido foi extraido dos PDFs encontrados.")
        for nome, motivo in arquivos_ignorados:
            print(f"Aviso: arquivo ignorado ({nome}): {motivo}")
        return

    print(f"{len(documentos)} paginas validas carregadas.")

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

    print(f"Documentos divididos em {len(chunks)} fragmentos (chunks).")
    print("Gerando embeddings e salvando no ChromaDB. Isso pode levar alguns instantes...")

    embeddings = OllamaEmbeddings(model=os.getenv("EMBEDDING_MODEL", "nomic-embed-text:latest"),
                                   base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))

    # Quando rebuild=False e base existe, carregamos e adicionamos; com rebuild=True ja limpamos antes.
    if CHROMA_PATH.exists() and not rebuild:
        db = Chroma(persist_directory=str(CHROMA_PATH), embedding_function=embeddings)
        db.add_documents(chunks)
    else:
        db = Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=str(CHROMA_PATH),
        )

    # Resumo objetivo
    chunks_por_eixo = {}
    for chunk in chunks:
        axis = (chunk.metadata or {}).get("axis", "desconhecido")
        chunks_por_eixo[axis] = chunks_por_eixo.get(axis, 0) + 1

    print("\nResumo da ingestao:")
    print(f"- Arquivos processados: {len(arquivos_processados)}")
    for nome, axis in arquivos_processados:
        print(f"  - {nome} (eixo: {axis})")
    print(f"- Arquivos ignorados: {len(arquivos_ignorados)}")
    for nome, motivo in arquivos_ignorados:
        print(f"  - {nome}: {motivo}")
    print("- Chunks por eixo:")
    for axis, total in sorted(chunks_por_eixo.items()):
        print(f"  - {axis}: {total}")
    print(f"- Total de chunks: {len(chunks)}")
    print(f"- Base vetorial persistida em: '{CHROMA_PATH}'")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingestao de PDFs para o ChromaDB do Tutor Crypto AI")
    parser.add_argument("--rebuild", action="store_true", help="Reconstroi a base vetorial do zero")
    args = parser.parse_args()

    os.makedirs(DATA_PATH, exist_ok=True)
    criar_banco_vetorial(rebuild=args.rebuild)
