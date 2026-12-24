# RAG Support Runbook & API Debugger

## Live Demo
- **Streamlit Cloud App:** [https://support-runbook-ai.streamlit.app](https://support-runbook-ai.streamlit.app)
- **LLM Mode:** Deterministic offline fallback (`mock`) by default — no API key required.

### Screenshots

**1. Grounded 401 OAuth Resolution (`GROUNDED_AND_VERIFIED`)**
![401 OAuth Grounded Resolution](docs/demo-401-verified.png)

**2. Anti-Hallucination Guardrail (`INSUFFICIENT_RUNBOOK_EVIDENCE — ESCALATE TO TIER 3`)**
![Tier 3 Escalation Guardrail](docs/demo-guardrail-escalation.png)

An end-to-end Retrieval-Augmented Generation (RAG) troubleshooting assistant built with **Python, FastAPI, ChromaDB, Sentence-Transformers, and Streamlit**. It retrieves exact internal runbooks, enforces anti-hallucination citation guardrails, and outputs dual formats: a **Customer Reply** and an **Engineering Escalation Packet**.

## Local Quickstart

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Build the local vector store
python ingest_runbooks.py

# 2. Run automated tests
pytest -v test_rag.py

# 3a. Launch Streamlit UI
streamlit run app_ui.py

# 3b. Or launch FastAPI backend (Swagger at http://localhost:8000/docs)
uvicorn main:app --reload
