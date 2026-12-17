# Operon - v0.1.0

**Operon** is an open-source, modular LangGraph-based CLI tool that automates scientific literature discovery and triage using local or lab-hosted LLMs (Ollama).

It separates **lightweight metadata exploration** (searching APIs, scoring abstracts `0–5`, expanding via co-citations) from **full-text ingestion**, so you build a clean, reproducible corpus before downloading heavy PDFs.

## Key Features

- **Multi-Project Workspaces:** Isolated TOML profiles (`data/profiles/<profile>.toml`) and storage directories (`data/<profile>/`) for each research topic.
- **Dual Discovery Pipelines:** Cyclic Boolean query expansion (`search`) and backward co-citation mining (`snowball`).
- **Multi-Provider Resilient Search:** Queries **Europe PMC**, **NCBI PubMed**, and **OpenAlex** with automatic fallback.
- **Local & Tailscale-Ready Inference:** Runs on local or remote GPU Ollama servers over Tailscale with structured Pydantic outputs (`ArticleEvaluation`).
- **Zero-Duplication Tracking:** Persists accepted papers (`index.json`), rejected papers (`history.json`), and run metrics (`runs.json`).
- **Zotero-Ready Export:** Exports curated articles directly to BibTeX (`.bib`).

## Quick Start

### Prerequisites
- Python 3.12+
- An accessible Ollama instance (local or remote over Tailscale) with a calibrated model (e.g. `qwen2.5:7b` or `qwen2.5:14b`):
  ```bash
  ollama pull qwen2.5:7b
  ```

### Installation
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Configuration
Create `~/.config/operon/config.toml` to point to your Ollama server:
```toml
[llm]
base_url = "http://localhost:11434"  # or Tailscale IP of your lab GPU server
model = "qwen2.5:7b"
```

### First Run
```bash
# 1. Create and configure a research profile
operon profile init my-topic

# 2. Run cyclic literature discovery
operon library search

# 3. Expand with co-cited foundational papers
operon library snowball

# 4. Check corpus progress and export to BibTeX
operon library status
operon library export
```

## Documentation

- **[GUIDE.md](GUIDE.md)** — Step-by-step SOP to start a new research project (no deep technical background required).
- **[CLI.md](CLI.md)** — Complete CLI reference, TOML configuration anatomy, and Tailscale remote GPU setup.
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — Internal LangGraph topology, state schemas, and provider design.
