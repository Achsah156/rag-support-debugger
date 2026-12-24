# RAG Support Runbook & API Debugger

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