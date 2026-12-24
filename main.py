from typing import List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from rag_engine import RAGEngine

app = FastAPI(
    title="RAG Support Runbook & API Debugger",
    description="Grounded troubleshooting assistant with citation verification and dual-output formatting.",
    version="1.0.0",
)

engine = RAGEngine()


class TicketRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Support ticket description or API error log.")
    top_k: Optional[int] = Field(default=3, ge=1, le=6)


class SourceChunk(BaseModel):
    runbook_id: str
    filename: str
    section_title: str
    doc_title: str
    similarity_score: float
    text: str


class TicketResponse(BaseModel):
    customer_response: str
    engineering_escalation_packet: str
    retrieved_sources: List[SourceChunk]
    grounding_status: str
    llm_provider: str


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "collection": engine.collection_name,
        "indexed_chunks": engine.collection.count(),
        "llm_provider": engine.llm.provider,
    }


@app.get("/runbooks")
def get_runbooks():
    return {"runbooks": engine.list_runbooks()}


@app.post("/resolve-ticket", response_model=TicketResponse)
def resolve_ticket(payload: TicketRequest):
    try:
        result = engine.resolve_ticket(payload.query, top_k=payload.top_k)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))