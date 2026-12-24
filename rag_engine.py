import os
import re
from pathlib import Path
from typing import List, Dict, Tuple

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

from ingest_runbooks import build_vector_index
from llm_client import LLMClient

load_dotenv()

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./vector_store")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "support_runbooks")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
DEFAULT_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.35"))
DEFAULT_TOP_K = int(os.getenv("TOP_K", "3"))

ESCALATION_STATUS = "INSUFFICIENT_RUNBOOK_EVIDENCE — ESCALATE TO TIER 3"


def verify_citations(
    generated_text: str,
    retrieved_chunks: List[Dict],
    threshold: float = DEFAULT_THRESHOLD,
) -> Tuple[bool, List[str], str]:
    """
    Citation & Grounding Guardrail:
    1. Rejects answers when top similarity score is below threshold.
    2. Extracts every [RB-XX] citation in generated_text and verifies it exists
       in the retrieved_chunks runbook_id set.
    Returns: (is_valid, invalid_citations, status_message)
    """
    if not retrieved_chunks:
        return False, [], ESCALATION_STATUS

    max_score = max(c["similarity_score"] for c in retrieved_chunks)
    if max_score < threshold:
        return False, [], ESCALATION_STATUS

    allowed_ids = {c["runbook_id"].upper() for c in retrieved_chunks}
    cited_ids = re.findall(r"\[(RB-\d+)\]", generated_text, re.IGNORECASE)
    invalid_citations = sorted({cid.upper() for cid in cited_ids if cid.upper() not in allowed_ids})

    if invalid_citations:
        return (
            False,
            invalid_citations,
            f"UNGROUNDED_CITATION_DETECTED: {invalid_citations}",
        )

    return True, [], "GROUNDED_AND_VERIFIED"


class RAGEngine:
    def __init__(
        self,
        persist_dir: str = CHROMA_PERSIST_DIR,
        collection_name: str = COLLECTION_NAME,
        embedding_model: str = EMBEDDING_MODEL,
        similarity_threshold: float = DEFAULT_THRESHOLD,
        top_k: int = DEFAULT_TOP_K,
    ):
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self.similarity_threshold = similarity_threshold
        self.top_k = top_k
        self.llm = LLMClient()
        self._ensure_index_exists()

        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=self.embedding_model
        )
        self.collection = self.client.get_collection(
            name=self.collection_name,
            embedding_function=self.embed_fn,
        )

    def _ensure_index_exists(self) -> None:
        """Auto-initializes the vector index if missing (for stateless cloud boots)."""
        persist_path = Path(self.persist_dir)
        if not persist_path.exists() or not any(persist_path.iterdir()):
            build_vector_index(
                persist_dir=self.persist_dir,
                collection_name=self.collection_name,
                embedding_model=self.embedding_model,
            )

    def retrieve(self, query: str, top_k: int | None = None) -> List[Dict]:
        """Retrieves top-k runbook chunks with cosine similarity scores (0.0 to 1.0)."""
        k = top_k or self.top_k
        results = self.collection.query(
            query_texts=[query],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )

        chunks: List[Dict] = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists):
            # Chroma cosine distance = 1 - cosine_similarity
            similarity = round(max(0.0, min(1.0, 1.0 - float(dist))), 4)
            chunks.append(
                {
                    "runbook_id": meta.get("runbook_id", "UNKNOWN"),
                    "filename": meta.get("filename", "unknown.md"),
                    "section_title": meta.get("section_title", "General"),
                    "doc_title": meta.get("doc_title", meta.get("filename", "Runbook")),
                    "similarity_score": similarity,
                    "text": doc,
                }
            )

        chunks.sort(key=lambda x: x["similarity_score"], reverse=True)
        return chunks

    def resolve_ticket(self, query: str, top_k: int | None = None) -> Dict:
        """End-to-end RAG ticket resolution with grounding and citation checks."""
        retrieved = self.retrieve(query, top_k=top_k)
        max_score = retrieved[0]["similarity_score"] if retrieved else 0.0

        # Pre-generation guardrail: never send low-relevance junk to the LLM
        if not retrieved or max_score < self.similarity_threshold:
            return {
                "customer_response": (
                    "Thank you for reaching out. We do not have a verified internal runbook "
                    "matching this specific issue yet. To avoid giving inaccurate instructions, "
                    "I have escalated your ticket directly to our Tier 3 Engineering team for manual review."
                ),
                "engineering_escalation_packet": (
                    f"**Status:** {ESCALATION_STATUS}\n"
                    f"**Query:** {query}\n"
                    f"**Top Similarity Score:** {max_score:.4f} "
                    f"(Threshold: {self.similarity_threshold:.2f})\n"
                    f"**Action Required:** Investigate manually and author a new runbook if recurring."
                ),
                "retrieved_sources": retrieved,
                "grounding_status": ESCALATION_STATUS,
                "llm_provider": self.llm.provider,
            }

        draft = self.llm.generate_resolution(query, retrieved)
        combined_text = (
            f"{draft.get('customer_response', '')}\n"
            f"{draft.get('engineering_escalation_packet', '')}"
        )

        is_valid, invalid_cites, status = verify_citations(
            combined_text, retrieved, threshold=self.similarity_threshold
        )

        if not is_valid:
            return {
                "customer_response": (
                    "I've escalated this ticket to Tier 3 Engineering for verification to ensure "
                    "you receive exact, validated troubleshooting steps."
                ),
                "engineering_escalation_packet": (
                    f"**Status:** {status}\n"
                    f"**Guardrail Triggered:** Model cited unverified runbooks {invalid_cites}.\n"
                    f"**Original Query:** {query}\n"
                    f"**Action Required:** Review retrieved sources manually."
                ),
                "retrieved_sources": retrieved,
                "grounding_status": status,
                "llm_provider": self.llm.provider,
            }

        return {
            "customer_response": draft["customer_response"],
            "engineering_escalation_packet": draft["engineering_escalation_packet"],
            "retrieved_sources": retrieved,
            "grounding_status": status,
            "llm_provider": self.llm.provider,
        }

    def list_runbooks(self) -> List[str]:
        runbooks_dir = Path(__file__).parent / "runbooks"
        return sorted(p.name for p in runbooks_dir.glob("*.md"))