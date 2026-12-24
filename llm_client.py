import os
import json
from typing import List, Dict
from dotenv import load_dotenv
import httpx

load_dotenv()


class LLMClient:
    """
    Modular LLM client supporting OpenAI, Gemini, and a deterministic offline
    mock fallback mode so the pipeline always runs without requiring API keys.
    """

    def __init__(self, provider: str | None = None):
        self.provider = (provider or os.getenv("LLM_PROVIDER", "mock")).lower()
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

        if self.provider == "openai" and not self.openai_key:
            self.provider = "mock"
        elif self.provider == "gemini" and not self.gemini_key:
            self.provider = "mock"

    def generate_resolution(self, query: str, retrieved_chunks: List[Dict]) -> Dict[str, str]:
        """Returns a dict with 'customer_response' and 'engineering_escalation_packet'."""
        if self.provider == "openai":
            return self._call_openai(query, retrieved_chunks)
        if self.provider == "gemini":
            return self._call_gemini(query, retrieved_chunks)
        return self._mock_fallback(query, retrieved_chunks)

    def _build_prompt(self, query: str, chunks: List[Dict]) -> str:
        context_block = "\n\n".join(
            f"Source [{c['runbook_id']}] ({c['filename']} - {c['section_title']}):\n{c['text']}"
            for c in chunks
        )
        return (
            "You are a Senior Technical Support & API Debugging Engineer.\n"
            "Answer STRICTLY using the provided runbook sources. Cite every runbook ID in brackets like [RB-01].\n"
            "Do NOT invent any Runbook ID that is not listed below.\n"
            "Return valid JSON with exactly two string keys:\n"
            '  "customer_response": clear, empathetic, actionable customer summary with citations.\n'
            '  "engineering_escalation_packet": technical root cause, diagnostics, resolution steps, and escalation triggers with citations.\n\n'
            f"INCIDENT REPORT:\n{query}\n\n"
            f"RUNBOOK SOURCES:\n{context_block}\n"
        )

    def _call_openai(self, query: str, chunks: List[Dict]) -> Dict[str, str]:
        prompt = self._build_prompt(query, chunks)
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "gpt-4o-mini",
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except Exception:
            return self._mock_fallback(query, chunks)

    def _call_gemini(self, query: str, chunks: List[Dict]) -> Dict[str, str]:
        prompt = self._build_prompt(query, chunks)
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.0-flash:generateContent?key={self.gemini_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        except Exception:
            return self._mock_fallback(query, chunks)

    def _mock_fallback(self, query: str, chunks: List[Dict]) -> Dict[str, str]:
        """Deterministic, grounded fallback using only the retrieved runbook chunks."""
        unique_ids = []
        for c in chunks:
            if c["runbook_id"] not in unique_ids:
                unique_ids.append(c["runbook_id"])

        citation_str = " ".join(f"[{rid}]" for rid in unique_ids)
        top = chunks[0]
        top_section = top["text"].split("\n\n", 1)[-1].strip()

        customer_response = (
            f"Thank you for reporting this issue. Based on our investigation of your API logs "
            f"and internal troubleshooting procedures {citation_str}, this matches a known pattern "
            f"documented under **{top['doc_title']}** ({top['section_title']}).\n\n"
            f"**Recommended Immediate Actions:**\n"
            f"1. Confirm the exact error code and timestamp in your client logs.\n"
            f"2. Follow the remediation checklist referenced in {citation_str} (retry backoff, clock sync, schema check, or certificate chain check as applicable).\n"
            f"3. Reply with your request ID and timestamp if the error persists after applying these steps so we can escalate directly to our engineering team."
        )

        sections_summary = "\n\n".join(
            f"### [{c['runbook_id']}] {c['section_title']} (score: {c['similarity_score']:.3f})\n"
            f"{c['text'].split(chr(10)+chr(10), 1)[-1].strip()}"
            for c in chunks
        )

        engineering_escalation_packet = (
            f"**Incident Summary:** {query}\n"
            f"**Primary Matched Runbook:** [{top['runbook_id']}] {top['filename']}\n"
            f"**Mode:** Deterministic Offline Fallback (Grounded in retrieved chunks)\n\n"
            f"{sections_summary}\n\n"
            f"**Extracted Primary Context:**\n{top_section[:400]}"
        )

        return {
            "customer_response": customer_response,
            "engineering_escalation_packet": engineering_escalation_packet,
        }