import os
import re
from pathlib import Path
from typing import List, Dict

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

load_dotenv()

RUNBOOKS_DIR = Path(__file__).parent / "runbooks"
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./vector_store")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "support_runbooks")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")


def extract_runbook_id(filename: str, content: str) -> str:
    """Extracts a normalized Runbook ID such as RB-01 from content or filename."""
    header_match = re.search(r"#\s*(RB-\d+)", content, re.IGNORECASE)
    if header_match:
        return header_match.group(1).upper()
    file_match = re.search(r"rb_(\d+)", filename, re.IGNORECASE)
    if file_match:
        return f"RB-{file_match.group(1)}"
    return filename.replace(".md", "").upper()


def chunk_markdown_by_headers(filepath: Path) -> List[Dict]:
    """
    Splits a Markdown runbook by '##' section headers while preserving
    metadata: runbook_id, filename, section_title, and document title.
    """
    raw_text = filepath.read_text(encoding="utf-8").strip()
    runbook_id = extract_runbook_id(filepath.name, raw_text)

    title_match = re.search(r"^#\s+(.+)$", raw_text, re.MULTILINE)
    doc_title = title_match.group(1).strip() if title_match else filepath.stem

    # Split on level-2 markdown headings (## )
    sections = re.split(r"(?m)^(?=##\s+)", raw_text)
    chunks: List[Dict] = []

    for idx, section in enumerate(sections):
        section = section.strip()
        if not section:
            continue

        lines = section.splitlines()
        first_line = lines[0].strip()

        if first_line.startswith("## "):
            section_title = first_line.replace("## ", "").strip()
        elif first_line.startswith("# "):
            # Skip standalone title-only header chunk if it has no body
            if len(lines) == 1:
                continue
            section_title = "Overview"
        else:
            section_title = "Overview"

        chunk_id = f"{runbook_id}_{idx}"
        enriched_text = f"[{runbook_id}] {doc_title} | Section: {section_title}\n\n{section}"

        chunks.append(
            {
                "id": chunk_id,
                "text": enriched_text,
                "metadata": {
                    "runbook_id": runbook_id,
                    "filename": filepath.name,
                    "section_title": section_title,
                    "doc_title": doc_title,
                },
            }
        )

    return chunks


def build_vector_index(
    runbooks_dir: Path = RUNBOOKS_DIR,
    persist_dir: str = CHROMA_PERSIST_DIR,
    collection_name: str = COLLECTION_NAME,
    embedding_model: str = EMBEDDING_MODEL,
) -> int:
    """Ingests all Markdown runbooks into a persistent ChromaDB collection."""
    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=embedding_model
    )

    # Recreate cleanly so updated/deleted runbooks stay in sync
    try:
        client.delete_collection(name=collection_name)
    except Exception:
        pass

    collection = client.create_collection(
        name=collection_name,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )

    md_files = sorted(runbooks_dir.glob("*.md"))
    if not md_files:
        raise FileNotFoundError(f"No markdown runbooks found in {runbooks_dir}")

    all_chunks: List[Dict] = []
    for md_file in md_files:
        all_chunks.extend(chunk_markdown_by_headers(md_file))

    collection.add(
        ids=[c["id"] for c in all_chunks],
        documents=[c["text"] for c in all_chunks],
        metadatas=[c["metadata"] for c in all_chunks],
    )

    print(
        f"Indexed {len(all_chunks)} chunks from {len(md_files)} runbooks "
        f"into '{persist_dir}' (collection='{collection_name}')."
    )
    return len(all_chunks)


if __name__ == "__main__":
    build_vector_index()