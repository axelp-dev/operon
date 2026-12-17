# Operon Changes

## TODO


---

## Unreleased

### Added

- Use `pyproject.toml` file for dependencies management & to define `operon` command. 
- `library search --query` params to use a dedicated new query when relaunching `search` command. 
- Implement commands history logging into `data/<profile>/runs.json` for multi-commands (`search` or `snowball`) history search saving. 
- Implement CLI interface (`main.py`) with `profile {init,list,use}` and `library {search,snowball,download,status}` subcommands.
- Add multi-project workspace management (`src/profiles.py`) with TOML syntax validation on init, isolated `data/<profile>/` storage, and `data/.active_profile` persistence.
- Add `OperonContext`, `SearchConfig`, and `SnowballConfig` dataclasses (`src/config.py`) injected into LangGraph nodes via `Runtime[OperonContext]`.
- Add `build_llm()` factory (`src/models.py`) with pre-flight HTTP healthcheck and model verification for Tailscale-hosted Ollama instances.
- Wire complete `build_snowball_graph()` pipeline (`fetch_refs -> filter -> read -> save_index`) sharing ingestion nodes with `build_search_graph()`.
- Implement batch OpenAlex outbound reference extraction (`fetch_references_batch_openalex`) and mixed ID/PMID hydration (`fetch_articles_by_ids`) in `src/library/providers.py`.
- Implement `node_fetch_refs` for co-citation ranking and candidate hydration in `src/library/nodes.py`.
- Implement `get_min_scored_articles()` in `src/library/storage.py` using Pydantic `ArticleMeta.model_validate()`.
- Write benchmark plotting script using Matplotlib & PDF output from existing generated JSON benchmark file.
- Add `matplotlib` to Python environment for benchmark plotting.
- Add benchmark script for Qwen model on articles evaluation.
- Use new `history.json` database for rejected articles saving:
  - Load `history.json` while filtering articles to prevent unnecessary LLM calls.
  - Save `history.json` with LLM rejected articles while indexing database.
- `OperonLogger.reading_progress()` and `OperonLogger.article()` for single-line article reading progress display.
- Branch LLM on query generation from extracted keywords.
- First working LangGraph loop (`nodes.py`, `state.py`, `providers.py`).

### Changed

- Put all LLM prompt into .toml config file. 
- Replace global `config.py` constants with dependency injection through LangGraph `context_schema=OperonContext`.
- Refactor graph states into `FetchState` and `SnowballState` inheriting from `BaseLibraryState` so ingestion nodes (`filter`, `read`, `save_index`) can be shared across independent graphs.
- Modularize `library` package (`graphs.py`, `llm_tasks.py`, `nodes.py`, `providers.py`, `state.py`, `storage.py`).

### Fixed

- Fix a division per zero in `library status` command. 
- Fix `yield_pct` display error on `library status` command. 
- Fix `runs.json` saves fatal error on `library snowball` command
- Put correct `n_iter` number into final cycle CLI display. 
- Add `n_iter == max_iter` check into `route_after_filter` route node to prevent non-stopping graph when no new articles are found. 


