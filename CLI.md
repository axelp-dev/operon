# Operon — CLI & Multi-Project Profiles Guide

Operon separates **compute infrastructure** (which Ollama server and model you use) from **scientific workspaces** (which research topic, queries, and corpus you are curating).

## 1. Two-Tier Configuration Architecture

### Global Infrastructure Config (`~/.config/operon/config.toml`)
Stored outside the Git repository in your user home directory. Defines the Ollama backend used across all projects (defaults to `http://localhost:11434` and `qwen2.5:3b` if omitted):

```toml
[llm]
base_url = "http://<remote-server-ip>:11434"  # Tailscale IP of GPU server or localhost
model = "qwen2.5:7b"
```

### Project Workspace Profiles (`data/profiles/<profile>.toml`)

Tracked in Git so lab members can share reproducible search configurations and curated corpora (`data/<profile>/index.json` & `history.json`). Each researcher's active selection is stored locally in `data/.active_profile` (Git-ignored).

```toml 
[project]
name = "mada-popgen"
description = "Human population genomics and admixture in Madagascar"

[prompt]
context = """
You are a scientific literature triage assistant.
Score 0-5 based on relevance to human population genomics in Madagascar and the Indian Ocean.
"""

[search]
max_results = 15
max_iter = 10
min_score = 3
seed_queries = [
    "(TITLE:Madagascar OR TITLE:Malagasy) AND (human OR Austronesian OR Bantu) AND (genomic OR genetic OR admixture)"
]
stop_keywords = [
    "human"
]

[snowball]
min_score = 4
min_refs = 2
max_selected = 15
```

## 2. CLI Reference (`python main.py`)

### Profile Management (`operon profile`)

- **`profile init <name>`**: Creates a new profile from the built-in template, opens `$EDITOR` (defaults to `vim`), validates TOML syntax via `tomllib`, initializes `data/<name>/{index.json,history.json,pdf/,xml/}`, and sets `<name>` as the active profile.
- **`profile list`**: Lists all profiles in `data/profiles/*.toml` and highlights the currently active workspace (`(*)`).
- **`profile use <name>`**: Switches the active workspace stored in `data/.active_profile`.

### Library Pipelines (`operon library`)

All `library` subcommands accept `-p / --profile <name>` to temporarily run against a specific profile without changing `data/.active_profile`.

- **`library search [--max-iter N] [--query str]`**: Executes `build_search_graph()` to iteratively query PubMed / Europe PMC / OpenAlex, score abstracts with Ollama, persist results to `data/<profile>/index.json` and `history.json`, and synthesize new Boolean queries.
- **`library snowball [--min-score S] [--min-refs R]`**: Executes `build_snowball_graph()` to extract outbound references from top-scored articles in `data/<profile>/index.json` via OpenAlex batching and evaluate co-cited foundational works.
- **`library status [--top N]`**: Displays corpus statistics and top-scored articles for the active profile.
- **`library export [--output PATH]`**: Export fetched library (only `index.json`) file into `.bib` file for Zotero import. 
- **`library download [--min-score S]`**: *(Planned)* Downloads Open Access PDF and JATS XML files into `data/<profile>/pdf/` and `data/<profile>/xml/`.

### Downstream Modules (Roadmap)

- **`ingest`**: *(Planned)* Parses downloaded JATS XML / PDF files into structured chunks for vector indexing.
- **`synth`**: *(Planned)* Recommends bioinformatic workflows and statistical methods from the ingested corpus.

## 3. Remote GPU Setup via Tailscale

To share a central Ollama GPU workstation across researchers without managing SSH keys or user accounts:

1. **On the GPU server:** Restrict Ollama to listen only on its Tailscale interface (`tailscale ip -4`, e.g. `100.71.163.9:11434`) via `sudo systemctl edit ollama.service` (`OLLAMA_HOST`), then run `sudo systemctl daemon-reload && sudo systemctl restart ollama.service`.
2. **On each researcher's workstation:** Join the lab Tailscale network, point `base_url` in `~/.config/operon/config.toml` to the Tailscale IP, and run `python main.py library search`. `build_llm()` automatically verifies endpoint reachability and model availability before starting execution.
