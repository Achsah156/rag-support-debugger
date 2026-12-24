import streamlit as st
from rag_engine import RAGEngine

st.set_page_config(
    page_title="RAG Support Runbook & API Debugger",
    page_icon="🛠️",
    layout="wide",
)


@st.cache_resource(show_spinner="Initializing vector index & embedding model...")
def load_rag_engine() -> RAGEngine:
    # Auto-builds ./vector_store on first cloud boot if missing
    return RAGEngine()


engine = load_rag_engine()

st.title("🛠️ RAG Support Runbook & API Debugger")
st.caption(
    f"Grounded Technical Support Assistant • Local Vector Search (ChromaDB + all-MiniLM-L6-v2) "
    f"• LLM Mode: `{engine.llm.provider}` • Indexed Chunks: `{engine.collection.count()}`"
)

if "ticket_input" not in st.session_state:
    st.session_state.ticket_input = ""

st.markdown("#### Quick Sample Incidents")
btn_col1, btn_col2, btn_col3 = st.columns(3)
with btn_col1:
    if st.button("🔑 401 OAuth Token Loop", use_container_width=True):
        st.session_state.ticket_input = (
            "Our production workers keep getting HTTP 401 invalid_grant on /oauth/token "
            "and entering an infinite refresh loop right after container deployment."
        )
with btn_col2:
    if st.button("⚡ 429 Webhook Retry Storm", use_container_width=True):
        st.session_state.ticket_input = (
            "Seeing HTTP 429 Too Many Requests with Retry-After headers and duplicate "
            "webhook events arriving after a brief downstream outage."
        )
with btn_col3:
    if st.button("❓ Out-of-Scope Query (Guardrail)", use_container_width=True):
        st.session_state.ticket_input = (
            "How do I bake a chocolate sourdough cake at 350 degrees?"
        )

left_col, right_col = st.columns([1, 1.3], gap="large")

with left_col:
    st.subheader("1. Incoming Ticket / API Error")
    query = st.text_area(
        "Paste customer error logs, HTTP status codes, or symptoms:",
        value=st.session_state.ticket_input,
        height=180,
        placeholder="e.g., 504 Gateway Timeout from ALB after 30 seconds...",
    )
    top_k = st.slider("Retrieved Runbook Chunks (Top-K)", min_value=1, max_value=5, value=3)
    resolve_clicked = st.button("🔍 Analyze & Generate Resolution", type="primary", use_container_width=True)

    st.divider()
    with st.expander("📚 Available Runbooks in Index"):
        for rb in engine.list_runbooks():
            st.markdown(f"- `{rb}`")

with right_col:
    st.subheader("2. Grounded Resolution Outputs")
    if resolve_clicked and query.strip():
        with st.spinner("Searching runbooks and verifying citations..."):
            result = engine.resolve_ticket(query.strip(), top_k=top_k)

        status = result["grounding_status"]
        if status == "GROUNDED_AND_VERIFIED":
            st.success(f"**Grounding Status:** `{status}`")
        else:
            st.error(f"**Grounding Status:** `{status}`")

        st.markdown("### Customer Reply")
        st.info(result["customer_response"])

        st.markdown("### Engineering Escalation Packet")
        st.markdown(result["engineering_escalation_packet"])

        st.markdown("### Cited Runbook Chunks")
        for idx, src in enumerate(result["retrieved_sources"], start=1):
            with st.expander(
                f"#{idx} [{src['runbook_id']}] {src['section_title']} "
                f"— Similarity: {src['similarity_score']:.3f} ({src['filename']})"
            ):
                st.code(src["text"], language="markdown")
    elif resolve_clicked:
        st.warning("Please enter a ticket description or click one of the sample incident buttons.")
    else:
        st.write("Select a sample incident on the left or paste an API error log to run the RAG pipeline.")