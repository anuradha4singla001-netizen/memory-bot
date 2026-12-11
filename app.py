"""
app.py
------
Main Streamlit UI — powered by Ollama (100% local, free, private).
"""

import streamlit as st
import streamlit.components.v1 as components
import os
from dotenv import load_dotenv

load_dotenv()

from ingestion.github_ingester  import ingest_repo
from ingestion.jira_ingester    import ingest_jira
from processing.chunker         import chunk_documents
from processing.graph_builder   import build_knowledge_graph, get_file_experts
from processing.graph_explorer  import build_graph_html
from storage.vector_store       import VectorStore
from query.rag_engine           import ask_memory, ask_memory_slack, get_available_models
from slack_bot                  import start_slack_bot

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="Codebase Memory Engine", layout="wide", page_icon="🧠")

st.markdown("""
<style>
.stTabs [data-baseweb="tab"] {
  background:#161b22; border-radius:6px; border:1px solid #30363d; padding:6px 16px;
}
.pill-green { display:inline-block; padding:2px 10px; border-radius:12px;
              font-size:12px; font-weight:600; background:#1a4721; color:#3fb950; }
.pill-blue  { display:inline-block; padding:2px 10px; border-radius:12px;
              font-size:12px; font-weight:600; background:#0d2137; color:#58a6ff; }
.pill-red   { display:inline-block; padding:2px 10px; border-radius:12px;
              font-size:12px; font-weight:600; background:#3d0000; color:#f85149; }
</style>
""", unsafe_allow_html=True)

# ── Header ───────────────────────────────────────────────────────────────────
st.title("🧠 Codebase Institutional Memory Engine")
st.caption("Powered by **Ollama** (100% local · private · free) · Ask anything about your codebase.")

# ── Session state ─────────────────────────────────────────────────────────────
for k, v in [("vs", None), ("graph", None), ("all_docs", []),
              ("slack_running", False), ("log", []), ("ollama_model", "llama3")]:
    if k not in st.session_state:
        st.session_state[k] = v

# ════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.header("⚙️ Ollama Setup")

    # ── Ollama status check ───────────────────────────────────────────────
    available_models = get_available_models()
    if available_models:
        st.markdown('<span class="pill-green">● Ollama is running</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="pill-red">● Ollama not detected</span>', unsafe_allow_html=True)
        st.caption("Run `ollama serve` in a terminal, then refresh.")

    # ── Model selector — shows only models you actually have pulled ───────
    st.markdown("**LLM Model** (for answering questions)")
    if available_models:
        st.session_state["ollama_model"] = st.selectbox(
            "model", available_models, label_visibility="collapsed"
        )
    else:
        st.caption("No models found. Run: `ollama pull llama3`")

    st.caption("Embedding model: `nomic-embed-text` (always used for search)")
    st.caption("Pull it once: `ollama pull nomic-embed-text`")

    st.divider()
    st.header("📥 Data Sources")

    # ── GitHub ───────────────────────────────────────────────────────────
    with st.expander("📦 GitHub"):
        repo_name    = st.text_input("Repo (e.g. microsoft/vscode)", key="gh_repo")
        github_token = st.text_input("GitHub token", type="password", key="gh_token",
                                     help="github.com/settings/tokens")
        if st.button("Ingest GitHub", use_container_width=True):
            if repo_name and github_token:
                with st.spinner(f"Reading {repo_name}..."):
                    docs = ingest_repo(repo_name, github_token)
                    st.session_state["all_docs"].extend(docs)
                    st.session_state["log"].append(f"✅ GitHub: {len(docs)} items from `{repo_name}`")
                st.success(f"{len(docs)} items ingested")
            else:
                st.warning("Fill in both fields")

    # ── Jira ─────────────────────────────────────────────────────────────
    with st.expander("🎫 Jira"):
        st.caption("Gives WHY context behind code changes.")
        jira_url     = st.text_input("Jira URL", key="j_url", placeholder="https://company.atlassian.net")
        jira_email   = st.text_input("Email", key="j_email")
        jira_token   = st.text_input("API token", type="password", key="j_token")
        jira_project = st.text_input("Project key (e.g. ENG)", key="j_project")
        if st.button("Ingest Jira", use_container_width=True):
            if all([jira_url, jira_email, jira_token, jira_project]):
                with st.spinner("Reading Jira..."):
                    docs = ingest_jira(jira_url, jira_email, jira_token, jira_project)
                    st.session_state["all_docs"].extend(docs)
                    st.session_state["log"].append(f"✅ Jira: {len(docs)} tickets from `{jira_project}`")
                st.success(f"{len(docs)} tickets")
            else:
                st.warning("Fill in all Jira fields")

    st.divider()

    # ── Build index ───────────────────────────────────────────────────────
    doc_count = len(st.session_state["all_docs"])
    st.markdown(f"**{doc_count} documents** ready to index")

    if st.button("🔨 Build Memory Index", use_container_width=True,
                 type="primary", disabled=(doc_count == 0)):
        with st.spinner("Embedding with Ollama (nomic-embed-text)..."):
            chunks = chunk_documents(st.session_state["all_docs"])
            vs = VectorStore(embed_model="nomic-embed-text")
            vs.add_documents(chunks)
            st.session_state["vs"] = vs

            G = build_knowledge_graph(st.session_state["all_docs"])
            st.session_state["graph"] = G

        st.success(f"✅ {len(chunks)} chunks indexed!")

    if st.session_state["vs"]:
        n = st.session_state["vs"].count()
        st.markdown(f'<span class="pill-green">● Index ready · {n} chunks</span>', unsafe_allow_html=True)
        if st.button("🗑️ Clear Index", use_container_width=True):
            st.session_state["vs"].clear()
            st.session_state["all_docs"] = []
            st.session_state["graph"]    = None
            st.session_state["log"]      = []
            st.rerun()

    # ── Ingestion log ─────────────────────────────────────────────────────
    if st.session_state["log"]:
        st.divider()
        st.markdown("**Log:**")
        for entry in st.session_state["log"]:
            st.markdown(entry)

    # ── Slack bot ─────────────────────────────────────────────────────────
    st.divider()
    st.markdown("**💬 Slack Bot**")
    if not st.session_state["slack_running"]:
        if st.button("Start Slack Bot", use_container_width=True,
                     disabled=(st.session_state["vs"] is None)):
            server = start_slack_bot(
                vector_store=st.session_state["vs"],
                ask_fn=ask_memory_slack,
                ollama_model=st.session_state["ollama_model"],
                port=3000
            )
            if server:
                st.session_state["slack_running"] = True
                st.rerun()
            else:
                st.error("Add SLACK_BOT_TOKEN + SLACK_SIGNING_SECRET to .env")
    else:
        st.markdown('<span class="pill-green">● Slack bot on :3000</span>', unsafe_allow_html=True)
        st.caption("Run `ngrok http 3000` to expose")


# ════════════════════════════════════════════════════════════════════════════
#  MAIN TABS
# ════════════════════════════════════════════════════════════════════════════
tab_qa, tab_graph, tab_expert= st.tabs([
    "💬 Ask the Memory",
    "🕸️ Graph Explorer",
    "👤 Find Expert"
])

# ── Tab 1: Q&A ───────────────────────────────────────────────────────────────
with tab_qa:
    st.subheader("Ask anything about your codebase history")

    examples = [
        "Why was the auth module rewritten?",
        "What caused the API outage?",
        "Who knows the payment service best?",
        "Why does login have a 30s timeout?",
        "What Jira ticket triggered the DB migration?",
        "What decisions were made last year?"
    ]
    cols = st.columns(3)
    for i, ex in enumerate(examples):
        if cols[i % 3].button(ex, key=f"ex_{i}", use_container_width=True):
            st.session_state["q_input"] = ex

    st.divider()

    question = st.text_input("Your question", key="q_input",
                             placeholder="e.g. Why was the payment service rewritten?",
                             label_visibility="collapsed")

    col_ask, col_model = st.columns([1, 2])
    ask_clicked = col_ask.button("Ask →", type="primary")
    col_model.caption(f"Using model: `{st.session_state['ollama_model']}`")

    if ask_clicked and question:
        if st.session_state["vs"] is None:
            st.warning("⚠️ Build the memory index first (sidebar → Build Memory Index)")
        else:
            with st.spinner(f"Asking {st.session_state['ollama_model']} locally..."):
                try:
                    answer = ask_memory(
                        question,
                        st.session_state["vs"],
                        model=st.session_state["ollama_model"]
                    )
                    st.markdown("### Answer")
                    st.markdown(answer)

                    with st.expander("📚 Sources used"):
                        results = st.session_state["vs"].search(question, n_results=5)
                        for r in results:
                            m = r["metadata"]
                            st.markdown(f"**{m.get('type','').upper()}** · `{m.get('author','')}` · {m.get('date','')}")
                            st.caption(r["content"][:250] + "...")
                            st.divider()
                except Exception as e:
                    st.error(f"Error: {e}")

# ── Tab 2: Graph Explorer ─────────────────────────────────────────────────────
with tab_graph:
    st.subheader("🕸️ Knowledge Graph Explorer")
    st.caption("Blue = engineers · Green = files · Amber = PRs · Purple = Jira. "
               "Click a node to highlight connections. Search top-right to filter.")

    if st.session_state["graph"] is None:
        st.info("Ingest data and build the index to see the graph.")
    else:
        G = st.session_state["graph"]
        authors = [n for n, d in G.nodes(data=True) if d.get("type") == "author"]
        files   = [n for n, d in G.nodes(data=True) if d.get("type") == "file"]

        c1, c2, c3 = st.columns(3)
        c1.metric("Engineers", len(authors))
        c2.metric("Files", len(files))
        c3.metric("Connections", G.number_of_edges())

        components.html(build_graph_html(G), height=660, scrolling=False)
        st.caption("💡 Scroll to zoom · drag background to pan · click node to highlight")

# ── Tab 3: Find Expert ────────────────────────────────────────────────────────
with tab_expert:
    st.subheader("👤 Who knows this file?")
    if st.session_state["graph"] is None:
        st.info("Build the memory index first.")
    else:
        G = st.session_state["graph"]
        file_nodes = sorted([n for n, d in G.nodes(data=True) if d.get("type") == "file"])
        if file_nodes:
            selected = st.selectbox("Pick a file", file_nodes,
                                    format_func=lambda x: f"{x.split('/')[-1]}  ({x})")
            if selected:
                experts = get_file_experts(G, selected)
                if experts:
                    st.success(f"**{len(experts)} engineer(s)** have history on `{selected}`")
                    for i, (expert, count) in enumerate(experts, 1):
                        edge = G.get_edge_data(expert, selected, {})
                        st.markdown(f"**{i}. {expert}** — {count} commit(s)")
                        if edge.get("commit_msg"):
                            st.caption(f"Last message: _{edge['commit_msg']}_")
                        if edge.get("date"):
                            st.caption(f"Last touched: {edge['date']}")
                        st.divider()
                else:
                    st.warning("No commit history found for this file.")
        else:
            st.info("No files in graph yet. Ingest a GitHub repo first.")

