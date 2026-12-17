# Operon — System Architecture (`library` Module)

## 1. Architectural Overview

Operon is designed as a **decoupled, multi-stage research pipeline**. Rather than relying on monolithic cloud APIs or downloading gigabytes of irrelevant PDFs upfront, the `library` module separates **lightweight metadata exploration** from **heavy full-text ingestion**.

Core design principles:

1. **Local & Tailscale-Secured Inference:** Semantic filtering and query planning run on local or lab-hosted Ollama instances (`ChatOllama`) exposed exclusively over an encrypted Tailscale network (`OLLAMA_HOST`).
2. **Metadata-Before-Assets:** Abstracts are scored (`0–5`) and filtered *before* triggering PDF/XML downloads.
3. **Dual-Topology State Machines:** Bibliographic discovery is split into two independent LangGraph workflows (`build_search_graph()` for cyclic Boolean query exploration and `build_snowball_graph()` for linear co-citation expansion) sharing a common ingestion pipeline (`filter -> read -> save_index`).
4. **Immutable Runtime Context (`OperonContext`):** Project configurations, LLM clients, loggers, and workspace paths are injected via LangGraph's `Runtime[OperonContext]` mechanism rather than global module variables.
5. **Multi-Project Workspace Isolation:** Each research project maintains its own TOML profile (`data/profiles/<profile>.toml`) and isolated storage directory (`data/<profile>/`).

```text
.
├── ARCHITECTURE.md
├── CHANGELOG.md
├── CLI.md
├── GUIDE.md
├── data
│   ├── .active_profile       # Ignored by Git; stores active project slug
│   ├── profiles
│   │   └── <profile>.toml    # Project-specific search/snowball/prompt config
│   └── <profile>
│       ├── history.json      # Rejected articles cache (Git-tracked)
│       ├── index.json        # Accepted articles metadata (Git-tracked)
│       ├── runs.json         # Run history with timestamps, models, and metrics
│       ├── operon.log        # Execution logs (Git-ignored)
│       ├── pdf/              # Full-text PDFs (Git LFS)
│       └── xml/              # Full-text JATS XML (Git LFS)
├── langgraph.json
├── main.py                   # CLI entrypoint (argparse)
├── pyproject.toml            # Packaging & `operon` CLI entrypoint
├── README.md
├── requirements.txt
└── src
    ├── __init__.py
    ├── config.py             # OperonContext, SearchConfig, SnowballConfig dataclasses
    ├── models.py             # ChatOllama factory with Tailscale healthcheck
    ├── profiles.py           # Profile discovery, editor init & TOML loader
    ├── logger.py             # Scoped ANSI console & file logger
    └── library
        ├── graphs.py         # Search & Snowball LangGraph builders
        ├── llm_tasks.py      # Structured LLM calls (parse_article, query gen)
        ├── nodes.py          # LangGraph nodes & conditional routers
        ├── providers.py      # Europe PMC, NCBI PubMed & OpenAlex clients
        ├── state.py          # TypedDict states & Pydantic v2 domain models
        └── storage.py        # JSON database I/O & score queries
```

### Transverse Modules (`src/`)

Despite a strict and modular architecture, some modules are stored directly in `src/` because they define global infrastructure and shared utilities:
- **`src/profiles.py`**: Manages project profiles in `data/profiles/*.toml`, active profile tracking (`data/.active_profile`), interactive `$EDITOR` initialization with TOML syntax validation (`tomllib`), and runtime loading of `~/.config/operon/config.toml`.
- **`src/config.py`**: Defines the `OperonContext`, `SearchConfig`, and `SnowballConfig` dataclasses, shared filesystem roots (`DATA_DIR`), and HTTP `HEADERS`.
- **`src/models.py`**: Provides the `build_llm()` factory to instantiate `ChatOllama` clients from `~/.config/operon/config.toml` with pre-flight endpoint and model validation, bounded context windows (`num_ctx`), and timeouts.
- **`src/logger.py`**: Provides a singleton `OperonLogger` (`log`) with scope-aligned ANSI console formatting (`SEARCH`, `FILTER`, `READ`, `INDEX`, `QUERY`, `WARN`, `INFO`), single-line progress updates (`\r`) during LLM evaluation, and full `DEBUG`-level file logging (`data/<profile>/operon.log`).

## 2. State Management (`src/library/state.py`)

LangGraph builds pipeline graphs using state objects that define the current execution state. Each node modifies the state by returning a dictionary of updates.
In this project, the graph's immutable configuration (`OperonContext`) is decoupled from the mutable execution state (`BaseLibraryState`). The former holds the profile settings and instantiated clients, while the latter tracks the articles processed during a run.

### Runtime Configuration (`OperonContext` — `src/config.py`)

Immutable execution parameters and instantiated clients are injected into every node via LangGraph's `Runtime[OperonContext]`:

- **`OperonContext`**:
  - `profile_name` (`str`) & `data_dir` (`Path`): Active project slug and isolated workspace directory (`data/<profile>/`), exposing `.index_path`, `.history_path`, and `.log_path`.
  - `prompts` / `context_prompt`: Domain-specific prompt templates (`context`, `evaluation`, `query_generation`) loaded from `data/profiles/<profile>.toml`.
  - `llm` (`ChatOllama`) & `log` (`OperonLogger`): Pre-configured model client and scoped logger instances.
  - `model_name` (`str`): Ollama model identifier recorded in `data/<profile>/runs.json`.
  - `search` (`SearchConfig`): Holds `max_results`, `max_iter`, `min_score`, `stop_keywords`, and `seed_queries`.
  - `snowball` (`SnowballConfig`): Holds `min_score`, `min_refs`, and `max_selected`.

### Graph States (`BaseLibraryState`, `FetchState`, `SnowballState` — `src/library/state.py`)

All graph states are `TypedDict` schemas inheriting from a shared `BaseLibraryState` so core ingestion nodes can be reused across independent pipelines without state conversion:

- **`BaseLibraryState` (Shared Ingestion Buffers):**
  - `raw_candidates` (`list[dict]`): Transient buffer holding raw `ArticleMeta` dicts fetched during the current step.
  - `new_articles` (`list[dict]`): Deduplicated candidates undergoing LLM evaluation and indexing.
  - `rejected_articles` (`list[dict]`): Transient buffer of articles rejected (`score < runtime.context.search.min_score`) before persistence to `data/<profile>/history.json`.
- **`FetchState(BaseLibraryState)` (`build_search_graph`):**
  - `next_queries` (`list[str]`): FIFO queue of pending Boolean search queries (seeded from `runtime.context.search.seed_queries`).
  - `seen_queries` (`list[str]`): History of executed queries preventing duplicate API calls within a session.
  - `n_iter` (`int`) / `max_iter` (`int`): Wave counters bounding cyclic graph execution.
- **`SnowballState(BaseLibraryState)` (`build_snowball_graph`):**
  - `selected_articles` (`list[dict]`): Seed articles retrieved from `data/<profile>/index.json` matching `runtime.context.snowball.min_score`.
  - `raw_references` (`list[str]`): Co-cited outbound reference identifiers extracted before candidate hydration.

### Domain Schemas (`src/library/state.py`)

- **`ArticleMeta`**: Canonical representation of a scientific paper (`pmid`, `pmcid`, `doi`, `title`, `year`, `abstract`, outbound citation `references`, `refs_explored` flag, `pdf_path`, `xml_path`, `evaluation`, and pipeline `status` tracking lifecycle transitions from `pending_filtering` / `pending_parsing` to `accepted_pending_download`, `rejected`, `no_content`, or `pending_parse`).
- **`ArticleEvaluation`**: Structured LLM output schema. Fields are intentionally ordered **`reasoning` -> `keywords` -> `score`** so local models articulate domain relevance *before* committing to an integer score (`0–5`).
- **`QueryBatch`**: Structured output schema used when delegating Boolean query synthesis to the LLM.

## 3. Control Flow & LangGraph Topology (`src/library/graphs.py` & `src/library/nodes.py`)

The `library` module exposes two independent compiled graphs in `src/library/graphs.py` that share the downstream `filter -> read -> save_index` nodes:

1. **Search Graph (`build_search_graph`):** A cyclic state machine iterating across Boolean query waves until `max_iter` is reached or `next_queries` is exhausted.

```text
[START]
   │
   ▼
(search) ◄──────────────────────────────────────────────┐
   │                                                    │
   ▼                                                    │
(filter: index.json + history.json)                     │
   │                                                    │
   ├──[0 new]──► [next_queries == 0 ?] ──(no)───────────┤
   │                   │                                │
[has new]            (yes)                              │
   │                   │                                │
   ▼                   ▼                                │
(read)               [END]                              │
   │                   ▲                                │
   ▼                   │                                │
(save: index.json + history.json)                       │
   │                   │                                │
   ▼                   │                                │
[n_iter >= max_iter ?] ──(yes)                          │
   │                   ▲                                │
  (no)                 │                                │
   │                   │                                │
   ▼                   │                                │
(build_queries: excl. seen_queries) ──[0 queries]───────┘
   │                                                    │
[has queries] ──────────────────────────────────────────┘
```

2. **Snowball Graph (`build_snowball_graph`):** A linear backward-citation expansion pipeline (`START -> fetch_refs -> filter -> read -> save_index -> END`) that mines outbound references from top-scored articles in `data/<profile>/index.json`, retains co-cited foundational works, and feeds them into the standard curation pipeline.

```text
[START]
   │
   ▼
(fetch_refs: index.json [score >= min_score] -> OpenAlex batch -> hydrate [refs >= min_refs])
   │
   ▼
(filter: excl. index.json + history.json)
   │
   ▼
(read: LLM parse_article)
   │
   ▼
(save_index: index.json + history.json)
   │
   ▼
 [END]
```

### Nodes (`src/library/nodes.py`)

1. **`search` (`node_search`)**: Pops `next_queries[0]`, queries scientific providers with sequential fallback, populates `raw_candidates`, appends the query to `seen_queries`, and increments `n_iter`.
2. **`filter` (`node_filter_existing_articles`)**: Loads both `data/<profile>/index.json` and `data/<profile>/history.json` via `src/library/storage.py` (`_load_json_database`) and discards any candidate whose `pmid` already exists in either store, flushing `raw_candidates` into `new_articles`.
3. **`read` (`node_read_articles`)**: Invokes `parse_article()` (`src/library/llm_tasks.py`) on each candidate in `new_articles`. Articles scoring `>= runtime.context.search.min_score` are kept in `new_articles` (`status="accepted_pending_download"`), while lower-scoring articles are routed to `rejected_articles` (`status="rejected"`).
4. **`save_index` (`node_save_index`)**: Upserts accepted `ArticleMeta` records into `data/<profile>/index.json` and rejected records into `data/<profile>/history.json` keyed by `pmid`.
5. **`generate_queries` (`node_build_queries_llm`)**: Calls `generate_llm_queries()` (`src/library/llm_tasks.py`) to synthesize new broad Boolean queries (at most two `AND` clauses, no field prefixes) from top-scoring articles (`score >= 4`) while deduplicating against `seen_queries`.
6. **`download` (`node_download`)**: Standalone node invoking `download_pmc_assets` for accepted articles with a `pmcid` (implemented in `nodes.py`, decoupled from the main search loop).
7. **`fetch_refs` (`node_fetch_refs`)**: Loads top-scoring seed articles (`score >= min_score`, capped at `max_selected`) from `data/<profile>/index.json` via `get_min_scored_articles()`, retrieves their outbound cited references in batch (`fetch_references_batch_openalex` with `fetch_article_references` fallback), ranks references by co-citation frequency (`>= min_refs`), and hydrates the top candidates into `raw_candidates` via `fetch_articles_by_ids()`.

## 4. External Data Providers (`src/library/providers.py`)

All search tools normalize heterogeneous API payloads into `ArticleMeta.model_dump()`:

| Priority | Provider | Endpoint / Mechanism | Notes |
| :--- | :--- | :--- | :--- |
| 1 | **Europe PMC** | `/europepmc/webservices/rest/search` (`resultType=core`) | Primary source; supports field tags (`TITLE:`, `ABSTRACT:`) and `OPEN_ACCESS:Y`. |
| 2 | **NCBI PubMed** | `esearch.fcgi` + `efetch.fcgi` (XML) | Fallback on HTTP 503 / timeout; parses JATS/PubMed XML via `xml.etree.ElementTree`. |
| 3 | **OpenAlex** | `https://api.openalex.org/works` (`filter=is_oa:true`) | High-availability fallback; reconstructs full abstracts from inverted word indices. |

Full-text retrieval (`download_pmc_assets`) is implemented as a standalone `@tool` accepting `pmid`, `pmcid`, `PDF_DIR`, `XML_DIR`, `HEADERS`, and optional `doi`, targeting Europe PMC (`fullTextPDF` / `fullTextXML`) with an **Unpaywall API** fallback via DOI.

### Citation & Hydration Endpoints (`src/library/providers.py`)

- **Batch Outbound References (`fetch_references_batch_openalex`)**: Resolves `referenced_works` (`W...` IDs) for up to 50 seed articles in a single HTTP request via DOI batching (with PMID batch fallback), falling back per-article to `OpenAlex -> NCBI PubMed (elink) -> Europe PMC (/references)`.
- **Batch Candidate Hydration (`fetch_articles_by_ids`)**: Hydrates mixed lists of OpenAlex Work IDs (`W...`) and numeric PMIDs into normalized `ArticleMeta` records ready for deduplication and LLM evaluation.

## 5. Integration into the Global Operon System

Within the broader Operon architecture, `data/<profile>/index.json` and `data/<profile>/xml/` act as the **clean interface boundary** between the `library` module and downstream reasoning agents:

1. **Module 1 (`library` — Current):** Queries biomedical APIs, executes the LangGraph semantic filtering and query expansion loop, and persists curated metadata (`data/<profile>/index.json`), rejection history (`data/<profile>/history.json`), and run metrics (`data/<profile>/runs.json`).
2. **Module 2 (`ingestion` — Planned):** Consumes `data/<profile>/index.json` and parses JATS XML / PDF files into structured section-level chunks (Methods, Cohorts, Bioinformatic Tools) stored in a vector/structured database.
3. **Module 3 (`synthesis` — Planned):** Downstream reasoning agents query the ingested knowledge base to recommend statistical methods and bioinformatic pipelines tailored to the active research project.

```text
[Module 1: library (Current)]
  Web APIs ──► LangGraph Filter & Query Loop ──► data/<profile>/index.json + xml/
                                                        │
[Module 2: ingestion (Planned)]                         ▼
  JATS XML / PDF Parser ──► Methods, Tools & Cohort Extraction ──► Vector / Structured Store
                                                        │
[Module 3: synthesis (Planned)]                         ▼
  Experimental Design Agents ──► Bioinformatic Workflow & Statistical Recommendations
```
````[cite: 4]

Tu as maintenant tes quatre docs (`README.md`, `CLI.md`, `GUIDE.md` et `ARCHITECTURE.md`) cohérentes et alignées les unes avec les autres.
