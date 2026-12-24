import pytest
from pathlib import Path

from ingest_runbooks import chunk_markdown_by_headers
from rag_engine import RAGEngine, verify_citations, ESCALATION_STATUS


@pytest.fixture(scope="module")
def rag_engine() -> RAGEngine:
    return RAGEngine()


def test_chunk_metadata_ingestion():
    rb_path = Path(__file__).parent / "runbooks" / "rb_01_oauth_token_expiry.md"
    chunks = chunk_markdown_by_headers(rb_path)

    assert len(chunks) >= 3
    first = chunks[0]
    assert first["metadata"]["runbook_id"] == "RB-01"
    assert first["metadata"]["filename"] == "rb_01_oauth_token_expiry.md"
    assert "section_title" in first["metadata"]
    assert first["metadata"]["section_title"] != ""


def test_retrieve_right_runbook_for_429(rag_engine: RAGEngine):
    query = "HTTP 429 Too Many Requests webhook retry storm with missing idempotency keys"
    results = rag_engine.retrieve(query, top_k=3)

    assert len(results) == 3
    top_hit = results[0]
    assert top_hit["runbook_id"] == "RB-02"
    assert top_hit["similarity_score"] >= 0.35


def test_reject_unrelated_query_safely(rag_engine: RAGEngine):
    query = "Best recipe for chocolate chip cookies and sourdough bread"
    result = rag_engine.resolve_ticket(query)

    assert result["grounding_status"] == ESCALATION_STATUS
    assert "Tier 3" in result["customer_response"]


def test_catch_fake_citation():
    retrieved_chunks = [
        {
            "runbook_id": "RB-01",
            "filename": "rb_01_oauth_token_expiry.md",
            "section_title": "Root Causes",
            "similarity_score": 0.78,
            "text": "Clock skew causes 401 invalid_grant.",
        }
    ]
    hallucinated_answer = "Fix clock skew per [RB-01] and restart Kafka per [RB-99]."

    is_valid, invalid_cites, status = verify_citations(hallucinated_answer, retrieved_chunks)

    assert is_valid is False
    assert "RB-99" in invalid_cites
    assert "UNGROUNDED_CITATION_DETECTED" in status