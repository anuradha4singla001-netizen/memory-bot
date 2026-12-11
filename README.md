# 🧠 Codebase Institutional Memory Engine

Ask questions about your codebase's history and get answers grounded in real evidence: commits, pull requests, and Jira tickets. Everything runs **locally** with [Ollama](https://ollama.com), so your code and history never leave your machine.

- **GitHub** tells you *what* changed and *who* changed it.
- **Jira** tells you *why* it was changed.
- **The memory engine** connects both so you can ask things like *"Why was the auth module rewritten?"* or *"Who knows the payment service best?"*

## Features

- 💬 **Ask the Memory**: natural-language Q&A over your repo and ticket history (RAG with ChromaDB + Ollama)
- 🕸️ **Graph Explorer**: interactive D3.js knowledge graph of engineers, files, PRs, and Jira tickets
- 👤 **Find Expert**: pick a file and see which engineers have touched it most
- 💬 **Slack bot** (optional): mention the bot in Slack and get answers from the same memory
- 🔒 **100% local**: embeddings and LLM both run through Ollama, no API keys or cloud LLM needed

## How it works

```
GitHub commits/PRs ─┐
                    ├─► chunker ─► Ollama embeddings ─► ChromaDB ─┐
Jira tickets ───────┘                                             ├─► Ollama LLM ─► answer
                    └─► graph builder (NetworkX) ─► Graph/Expert  │
                                          question ─► similarity search
```

1. **Ingest**: pull commits, PRs, and Jira tickets.
2. **Chunk**: split long documents into overlapping pieces (400 words, 50 overlap).
3. **Embed and store**: `nomic-embed-text` turns chunks into vectors saved in ChromaDB.
4. **Retrieve and answer**: the 8 most relevant chunks are sent to your Ollama model, which answers using only that context.

## Project structure

```
.
├── app.py                      # Streamlit UI
├── slack_bot.py                # Optional Slack integration
├── requirements.txt
├── .env                        # Slack secrets (not committed)
├── ingestion/
│   ├── github_ingester.py      # Commits + pull requests
│   └── jira_ingester.py        # Tickets + comments
├── processing/
│   ├── chunker.py              # Overlapping text chunks
│   ├── graph_builder.py        # NetworkX knowledge graph
│   └── graph_explorer.py       # D3.js graph visual
├── storage/
│   └── vector_store.py         # ChromaDB + Ollama embeddings
└── query/
    └── rag_engine.py           # Retrieval + Ollama answering
```

Each of the four folders also contains an empty `__init__.py`.

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- A GitHub personal access token (for GitHub ingestion)
- Optional: Jira API token, Slack app, ngrok

## Setup

### 1. Install Ollama and pull the models

Run each command on its own:

```bash
ollama pull llama3
```

```bash
ollama pull nomic-embed-text
```

`llama3` answers questions. `nomic-embed-text` is used for search. You can swap in any chat model you have pulled (for example `mistral`) from the sidebar dropdown.

### 2. Create a virtual environment and install dependencies

macOS / Linux:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Windows:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 3. (Optional) Configure Slack

Create a `.env` file in the project root:

```
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...
```

GitHub and Jira credentials are entered in the app sidebar, so they don't go in `.env`.

### 4. Run

Make sure Ollama is running (the llama icon in the menu bar on macOS, or `ollama serve`), then:

```bash
streamlit run app.py
```

The app opens at http://localhost:8501.

## Usage

1. Check that the sidebar shows **● Ollama is running**.
2. **GitHub**: expand the section, enter the repo as `owner/repo` (not a full URL) and a token, then click **Ingest GitHub**.
3. **Jira** (optional): enter your Jira URL, email, API token, and project key, then click **Ingest Jira**.
4. Click **🔨 Build Memory Index**.
5. Use the tabs:
   - **Ask the Memory**: type a question or click an example.
   - **Graph Explorer**: scroll to zoom, drag to pan, click a node to highlight its connections, and use the search box to filter.
   - **Find Expert**: choose a file to see who has the most history on it.

### GitHub token permissions

Create a token at https://github.com/settings/tokens.

- **Classic token**: tick the `repo` scope for private repos (public repos need no scopes).
- **Fine-grained token**: grant **Contents: Read** and **Pull requests: Read** on the target repo.

A `404 Not Found` error usually means the repo name is mistyped or the token can't see a private repo.

### Slack bot (optional)

1. Add `SLACK_BOT_TOKEN` and `SLACK_SIGNING_SECRET` to `.env`.
2. Build the index, then click **Start Slack Bot** in the sidebar (it listens on port 3000).
3. Expose it with ngrok:
   ```bash
   ngrok http 3000
   ```
4. In your Slack app settings, set the Event Subscriptions Request URL to your ngrok URL and subscribe to the `app_mention` event.
5. In Slack, type `@memorybot why was auth rewritten?`

## Notes and limitations

- The index is saved to `./chroma_db`, but the app **does not reload it automatically** on restart. Re-ingest and rebuild after restarting.
- The knowledge graph is built in memory each session and is not persisted.
- **Clear Index** permanently deletes the stored ChromaDB collection.
- Answer quality depends on the local model you choose. Larger models give better answers but run slower.
- Ingestion defaults: 300 commits, 150 closed PRs, 300 Jira tickets. Adjust these in the ingester functions.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Ollama not detected" | Open the Ollama app or run `ollama serve`, then refresh |
| Embedding fails | Run `ollama pull nomic-embed-text` |
| GitHub `404 Not Found` | Use `owner/repo` format, and check token permissions for private repos |
| `ModuleNotFoundError: ingestion` | Make sure the four folders exist with their `__init__.py` files, and run from the project root |
| Slack bot won't start | Check `.env` has both Slack values |

## Tech stack

Streamlit · ChromaDB · Ollama · NetworkX · D3.js · PyGithub · Jira REST API

## Security

Never commit `.env`, tokens, `venv/`, or `chroma_db/`. Use a `.gitignore` containing:

```
venv/
__pycache__/
.env
chroma_db/
graph.json
.DS_Store
```
