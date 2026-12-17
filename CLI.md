# Operon — CLI & Configuration Reference

Operon separates **compute infrastructure** (which Ollama server and model you use) from **scientific workspaces** (which research topic, prompts, and corpus you are curating).

## 1. Two-Tier Configuration

### Global Infrastructure Config (`~/.config/operon/config.toml`)
Stored outside the Git repository. Defines the Ollama backend used across all projects (defaults to `http://localhost:11434` and `qwen2.5:3b` if omitted):

```toml
[llm]
base_url = "http://<remote-server-ip>:11434"  # Tailscale IP or localhost
model = "qwen2.5:7b"
```

### Project Workspace Profiles (`data/profiles/<profile>.toml`)
Tracked in Git so lab members can share reproducible search configurations and curated corpora (`data/<profile>/index.json` & `history.json`). The currently active profile is stored locally in `data/.active_profile` (Git-ignored).

```toml
[project]
name = "mada-popgen"
description = "Human population genomics and admixture in Madagascar"

[prompt]
context = """
You are evaluating scientific abstracts for a research project on human population genetics and the genetic origins of Madagascar.
Rate relevance from 0 to 5 using calibration examples:
- Score 5: Directly studies the target topic.
- Score 4: Closely related regional/thematic study.
- Score 3: Useful methods or background.
- Score 0: Unrelated / non-human / off-topic.
"""

evaluation = """
Strictly return the structured evaluation:
- score: integer from 0 to 5.
- keywords: 3 to 5 concise English scientific keywords if relevant, else empty list.
- reasoning: 2-sentence analysis explaining the score.
"""

query_generation = """
Generate 3 broad Boolean search queries using plain terms and uppercase AND / OR.
Do NOT use field prefixes like TITLE: or ABSTRACT:.
"""

[search]
max_results = 20
max_iter = 5
min_score = 3
seed_queries = [
  "(Madagascar OR Malagasy) AND (admixture OR Austronesian OR Bantu)"
]
stop_keywords = ["madagascar", "malagasy", "population", "genetics"]

[snowball]
min_score = 4
min_refs = 2
max_selected = 15
```

## 2. CLI Reference (`operon`)

### Profile Management (`operon profile`)

| Command | Description |
| :--- | :--- |
| `operon profile init <name>` | Creates `data/profiles/<name>.toml` from template, opens `$EDITOR`, validates TOML syntax, initializes `data/<name>/`, and sets it active. |
| `operon profile list` | Lists all available profiles in `data/profiles/*.toml` and marks the active one (`(*)`). |
| `operon profile use <name>` | Switches the active profile stored in `data/.active_profile`. |

### Library Pipelines (`operon library`)

All `library` subcommands accept `-p / --profile <name>` to target a specific profile without changing `data/.active_profile`, and `-c / --config <path>` to override the config file path.

| Command | Options | Description |
| :--- | :--- | :--- |
| `operon library search` | `--max-iter N`, `-q / --query STR` | Runs `build_search_graph()` to query PubMed / Europe PMC / OpenAlex, score abstracts with Ollama, save results to `index.json` / `history.json`, log the run in `runs.json`, and synthesize new queries. |
| `operon library snowball` | `--min-score S`, `--min-refs R` | Runs `build_snowball_graph()` to extract outbound references from top-scored articles via OpenAlex batching and evaluate co-cited foundational works. |
| `operon library status` | `--top N` (default: `10`) | Displays corpus statistics, score distribution, last runs from `runs.json`, top articles, and a heuristic next-step tip. |
| `operon library export` | `--min-score S` (default: `3`), `-o / --output PATH` | Exports accepted articles from `index.json` to a BibTeX file (default: `data/<profile>/library.bib`) ready for Zotero import. |
| `operon library download` | `--min-score S` (default: `3`) | *(Planned)* Downloads Open Access PDF and JATS XML files into `data/<profile>/pdf/` and `xml/`. |

### Downstream Modules (Roadmap)

- **`operon ingest`**: *(Planned)* Parses downloaded JATS XML / PDF files into structured chunks for vector indexing.
- **`operon synth`**: *(Planned)* Recommends bioinformatic workflows and statistical methods from the ingested corpus.
