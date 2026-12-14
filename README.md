# Operon

**Operon** is an open-source, modular multi-agent LangGraph-based system to automate scientific literature research and experimental methodology testing.

## Key Features (Library Module)

- **Multi-Project Profiles & CLI:** Manage isolated research workspaces (`operon profile init`, `list`, `use`), each with its own TOML configuration (`data/profiles/<profile>.toml`) and storage directory (`data/<profile>/`).
- **Tailscale-Ready Remote GPU Inference:** Connects directly to local or remote Ollama servers over an encrypted Tailscale network via `~/.config/operon/config.toml` with pre-flight endpoint and model validation.
- **Dual Discovery Pipelines (Search & Snowball):** Combines cyclic LLM-driven Boolean query expansion (`build_search_graph`) with co-citation reference mining (`build_snowball_graph`) to surface foundational papers cited across top-scoring articles.
- **Multi-Provider Resilient Search:** Queries **Europe PMC**, **NCBI PubMed (E-utilities)**, and **OpenAlex** with automatic failover against HTTP `503` errors and network timeouts.
- **Local-First Semantic Evaluation:** Uses local Ollama models (`qwen2.5:3b` / `qwen3:4b`) with Pydantic structured outputs (`ArticleEvaluation`) to score abstracts (`0–5`) and reject non-human or off-topic studies before downloading heavy full-text files.
- **Dynamic Query Generation:** Synthesizes new broad Boolean search queries using local LLM calls grounded on top-scoring articles and extracted keywords.
- **Zero-Duplication Indexing & History:** Deduplicates candidates against session query history (`seen_queries`), persistent accepted storage (`data/index.json`), and persistent rejection cache (`data/history.json`).
- **Structured Scoped Logging:** Provides color-coded, single-line console progress updates alongside full `DEBUG`-level execution logs in `data/operon.log`.

## Project Structure

```text
.
├── ARCHITECTURE.md
├── CHANGELOG.md
├── CLI.md
├── data
│   ├── .active_profile
│   ├── <profile-name>
    │   ├── index.json
    │   ├── history.json
    │   ├── runs.json
    │   └── operon.log
│   └── profiles
    │   └── <profile-name>.toml
├── langgraph.json
├── main.py
├── README.md
├── requirements.txt
└── src
    ├── __init__.py
    ├── config.py
    ├── library
    │   ├── graphs.py
    │   ├── llm_tasks.py
    │   ├── nodes.py
    │   ├── providers.py
    │   ├── state.py
    │   └── storage.py
    ├── logger.py
    ├── profiles.py
    └── models.py
```

## Prerequisites & Setup

* Python 3.12+ and a local Ollama instance running on macOS or Linux.
* Pull a lightweight local model calibrated for structured JSON output (on local or remote machine): 

```bash
ollama pull qwen2.5:3b
```

* Create and activate the virtual environment, then install dependencies:

```bash
python -m venv .venv 
source .venv/bin/activate 
pip install -r requirements.txt
```

* Configure your global Ollama endpoint in `~/.config/operon/config.toml`:
```toml
[llm]
base_url = "http://<remote-server-ip>:11434"  # Tailscale IP or http://localhost:11434
model = "qwen2.5:7b"
```


## CLI Usage

Initialize a CLI research profile for each project (open `$EDITOR` to customize prompts and library search / snowball params, then creates `data/<profile>`): 
```bash
python main.py profile init mada-popgen 
python main.py profile list
```

Run cyclic Boolean literature discovery on the active profile:
```bash
python main.py library search 
```

Expand your corpus using backward co-citation snowballing from top-scoring articles:
```bash 
python main.py library snowball
```

Curated articles, evaluation scores, reasoning, and extracted keywords are incrementally saved to `data/index.json`, while rejected candidates are cached in `data/history.json` to avoid redundant LLM evaluations across runs.

See CLI_PROFILES.md for full CLI options, profile TOML anatomy, and Git/LFS collaboration workflows, and ARCHITECTURE.md for internal LangGraph design.
