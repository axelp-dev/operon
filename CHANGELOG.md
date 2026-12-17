# Operon Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

---

## [0.1.0] - 2026-12-17

Initial release of **Operon** (`library` module): multi-project CLI tool for local/Tailscale-backed scientific literature discovery, LLM triage, and co-citation snowballing.

### Added

- **Packaging & CLI (`pyproject.toml`, `main.py`)**:
  - Added `pyproject.toml` for dependency management and global `operon` CLI entrypoint.
  - Implemented `profile {init,list,use}` and `library {search,snowball,status,export}` subcommands (with `download` scaffolded).
  - Added `library search --query` flag to run an ad-hoc query without modifying the profile TOML.
  - Added `library export` command to export curated articles (`index.json`) to BibTeX (`.bib`) for Zotero.
- **Multi-Project Workspaces (`src/profiles.py`, `src/config.py`)**:
  - Implemented isolated profile management with `data/profiles/<profile>.toml`, TOML syntax validation on init, `data/<profile>/` storage, and `data/.active_profile` tracking.
  - Added `OperonContext`, `SearchConfig`, and `SnowballConfig` dataclasses injected into LangGraph nodes via `Runtime[OperonContext]`.
  - Implemented run history logging in `data/<profile>/runs.json` for `search` and `snowball` executions.
- **Local & Remote LLM Inference (`src/models.py`)**:
  - Added `build_llm()` factory with pre-flight HTTP healthcheck and model availability verification for local or Tailscale-hosted Ollama servers.
- **LangGraph Discovery Pipelines (`src/library/`)**:
  - Built cyclic Boolean query exploration graph (`build_search_graph()`) with dynamic LLM query generation grounded on extracted keywords.
  - Built linear co-citation expansion graph (`build_snowball_graph()`) sharing ingestion nodes (`filter -> read -> save_index`) with `build_search_graph()`.
  - Implemented batch OpenAlex outbound reference extraction (`fetch_references_batch_openalex`) and mixed ID/PMID hydration (`fetch_articles_by_ids`) in `providers.py`.
  - Implemented `node_fetch_refs` for co-citation ranking and candidate hydration in `nodes.py`.
  - Implemented `get_min_scored_articles()` in `storage.py` using Pydantic `ArticleMeta.model_validate()`.
- **Persistent Storage & Logging**:
  - Added `history.json` database to cache rejected articles and prevent redundant LLM evaluations across runs.
  - Added `OperonLogger.reading_progress()` and `OperonLogger.article()` for single-line article evaluation progress display.
- **Documentation & Benchmarks**:
  - Restructured documentation into `README.md` (overview & quickstart), `CLI.md` (command & TOML reference), `GUIDE.md` (non-technical SOP), and `ARCHITECTURE.md` (LangGraph & provider architecture).
  - Added Qwen evaluation benchmark script and Matplotlib PDF plotting script.

### Changed

- Externalized all LLM prompts (`context`, `evaluation`, `query_generation`) into `data/profiles/<profile>.toml`.
- Replaced global `config.py` constants with dependency injection via LangGraph `context_schema=OperonContext`.
- Refactored graph states into `FetchState` and `SnowballState` inheriting from `BaseLibraryState` so core ingestion nodes can be reused across graphs.
- Modularized the `library` package (`graphs.py`, `llm_tasks.py`, `nodes.py`, `providers.py`, `state.py`, `storage.py`).

### Fixed

- Fixed division by zero in `library status` on empty corpora.
- Fixed `yield_pct` display formatting error in `library status`.
- Fixed fatal error when saving `runs.json` during `library snowball`.
- Fixed incorrect `n_iter` value in the final cycle CLI display.
- Added `n_iter == max_iter` guard in `route_after_filter` to prevent infinite loops when no new articles are found.
