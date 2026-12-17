# ==========================================================
#                   Nodes
# ==========================================================

import json
from datetime import datetime

from langgraph.runtime import Runtime

from src.config import OperonContext
from src.library.llm_tasks import generate_llm_queries, parse_article
from src.library.providers import (
    download_pmc_assets,
    fetch_article_references,
    fetch_articles_by_ids,
    fetch_references_batch_openalex,
    search_europe_pmc,
    search_ncbi_pubmed,
    search_openalex,
)
from src.library.state import BaseLibraryState, FetchState, SnowballState
from src.library.storage import _load_json_database, get_min_scored_articles

# --- PROVIDERS -------------------------------

SEARCH_PROVIDERS = [
    ("NCBI_PubMed", search_ncbi_pubmed),
    ("EuropePMC", search_europe_pmc),
    ("OpenAlex", search_openalex),
]


# --- NODES -------------------------------


def node_fetch_refs(state: SnowballState, runtime: Runtime[OperonContext]) -> dict:
    """Get articles from current library and
    extend it using cited references"""

    # --- Step 1 : Get articles from actual librry ---
    index = _load_json_database(db_path=runtime.context.index_path)
    articles = get_min_scored_articles(
        index=index,
        min_score=runtime.context.snowball.min_score,
        max_articles=runtime.context.snowball.max_selected,
    )

    # --- Step 2 : fetch references for article batch ---
    # Use OpenAlex provider
    batch_refs = fetch_references_batch_openalex(articles)

    refs_2_arts: dict[str, set[str]] = {}
    for art in articles:
        refs = batch_refs.get(art.pmid) or fetch_article_references(
            art, runtime.context.log
        )
        art.references = refs
        for ref in refs:
            refs_2_arts.setdefault(ref, set()).add(art.pmid)

    # --- Step 3 : Get most cited references ---
    top_ref_ids = [
        ref
        for ref, pmids in sorted(
            refs_2_arts.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )
        if len(pmids) >= runtime.context.snowball.min_refs
    ][: runtime.context.snowball.max_selected]

    runtime.context.log.search(
        msg=f"Found {len(refs_2_arts)} unique refs -> hydrating top {len(top_ref_ids)} (min_refs={runtime.context.snowball.min_refs})"
    )
    hydrated_candidates = fetch_articles_by_ids(top_ref_ids)

    # --- Save Query in runs.json ---
    # Open data/<profile>/runs.json
    runs = _load_json_database(runtime.context.runs_saves)
    # Get next run key
    run_key = len(runs.keys())
    # Create dictionnary to dump
    runs[run_key] = {
        "timestamp": str(datetime.now())[:17],
        "command": "snowball",
        "new_references": len(hydrated_candidates),
        "model": runtime.context.model_name,
        "candidated_evaluated": None,
        "accepted": None,
        "rejected": None,
    }
    # Dump content
    runtime.context.runs_saves.write_text(
        json.dumps(runs, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {"raw_candidates": hydrated_candidates}


def node_search(state: FetchState, runtime: Runtime[OperonContext]) -> dict:
    """
    Deterministic searching node with automatic provider fallback.
    """
    runtime.context.log.wave(state["n_iter"] + 1, state["max_iter"])

    # Get next query
    query = state["next_queries"][0]

    results = []
    for provider_name, search_tool in SEARCH_PROVIDERS:
        try:
            results = search_tool.invoke(
                {"query": query, "max_results": runtime.context.search.max_results}
            )
            runtime.context.log.query(
                f"({provider_name}) Found {len(results)} articles using {query}"
            )
            break  # Succès -> on sort de la boucle de fallback
        except Exception as exc:
            runtime.context.log.warn(
                f"({provider_name}) Failed ({type(exc).__name__}), trying next provider..."
            )

    return {
        "raw_candidates": results,
        "n_iter": state["n_iter"] + 1,
        "seen_queries": state["seen_queries"] + [query],
    }


def node_filter_existing_articles(
    state: BaseLibraryState, runtime: Runtime[OperonContext]
) -> dict:
    """Filter existing articles in FetchState["raw_candidates"]
    and return only non existing articles.
    Modify state 'new_articles' list and re-init 'raw_candidates' one.
    """

    # --- Load JSON database ---
    # index.json -> saved articles
    index = _load_json_database(runtime.context.index_path)
    history = _load_json_database(runtime.context.history_path)

    # --- Create new_items dict ---
    new_items = []
    for art in state["raw_candidates"]:
        if art["pmid"] not in index and art["pmid"] not in history:
            art["status"] = "pending_parsing"
            new_items.append(art)

    # --- Save Query in runs.json (only for search command) ---
    executed_query = None
    if state.get("seen_queries"):
        executed_query = state["seen_queries"][-1]
    elif state.get("next_queries"):
        executed_query = state["next_queries"][0]
    remaining_queries = state["next_queries"][1:] if state.get("next_queries") else []

    if executed_query is not None:
        # --- Save Query in runs.json ---
        runs = _load_json_database(runtime.context.runs_saves)
        run_key = str(len(runs.keys()))
        executed_query = (
            state["seen_queries"][-1]
            if state["seen_queries"]
            else state["next_queries"][0]
        )

        is_empty = len(new_items) == 0
        runs[run_key] = {
            "timestamp": str(datetime.now())[:17],
            "command": "search",
            "query": executed_query,
            "model": runtime.context.model_name,
            "candidated_evaluated": 0 if is_empty else None,
            "accepted": 0 if is_empty else None,
            "rejected": 0 if is_empty else None,
        }
        remaining_queries = state["next_queries"][1:]

        # Dump content
        runtime.context.runs_saves.write_text(
            json.dumps(runs, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    runtime.context.log.filter(
        f"Keeping {len(new_items)} articles from {len(state['raw_candidates'])} raw candidates"
    )
    return {"new_articles": new_items, "next_queries": remaining_queries}


def node_read_articles(
    state: BaseLibraryState, runtime: Runtime[OperonContext]
) -> dict:
    """Read all articles using Ollama model to retrieve
    methods, keywords and related articles"""

    runtime.context.log.read(
        f"Starting reading {len(state['new_articles'])} articles..."
    )

    accepted_articles = []
    rejected_articles = []
    # Call model for all pending_parsing articles
    total = len(state["new_articles"])
    for i, art in enumerate(state["new_articles"], start=1):
        if art["status"] == "pending_parsing":
            uid = art.get("doi") or art["pmid"]
            runtime.context.log.reading_progress(i, total, uid)

            # Build article str
            article_str = f"""title : {art["title"]}, year : {art["year"]}, abtract : {art["abstract"]}"""

            # Call the tool
            eval = parse_article(
                llm=runtime.context.llm,
                context=runtime.context.context_prompt,
                article_str=article_str,
                evaluation_prompt=runtime.context.evaluation_prompt,
            )
            keep = eval.score >= runtime.context.search.min_score
            runtime.context.log.article(i, total, uid, eval.score, keep)

            if keep:
                # Append the eval to the article
                art["evaluation"] = eval.model_dump()
                art["status"] = "accepted_pending_download"
                # Append the article to saved ones
                accepted_articles.append(art)
            else:
                art["evaluation"] = eval.model_dump()
                art["status"] = "rejected"
                rejected_articles.append(art)

    return {"new_articles": accepted_articles, "rejected_articles": rejected_articles}


def node_save_index(state: BaseLibraryState, runtime: Runtime[OperonContext]) -> dict:
    """
    Save new_articles into index.json database
    & puh 'rejected_articles' into history.json to prevent
    future parsings
    """

    # --- Load JSON database ---
    index = _load_json_database(runtime.context.index_path)
    history = _load_json_database(runtime.context.history_path)

    # --- Save articles ---
    # Computate stats on articles
    for art in state["new_articles"]:
        index[art["pmid"]] = art

    for art in state["rejected_articles"]:
        history[art["pmid"]] = art

    # --- Save Query in runs.json ---
    # Open data/<profile>/runs.json
    runs = _load_json_database(runtime.context.runs_saves)
    # Update current run dump with articles stats
    current_key = list(runs.keys())[-1]
    runs[current_key]["candidated_evaluated"] = len(state["raw_candidates"])
    runs[current_key]["accepted"] = len(state["new_articles"])
    runs[current_key]["rejected"] = len(state["rejected_articles"])
    # Dump content
    runtime.context.runs_saves.write_text(
        json.dumps(runs, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    runtime.context.index_path.write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    runtime.context.history_path.write_text(
        json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    runtime.context.log.index(
        f"Saved {len(state['new_articles'])} accepted articles in {runtime.context.index_path}"
    )
    runtime.context.log.index(
        f"Saved {len(state['rejected_articles'])} rejected articles in {runtime.context.history_path}"
    )
    return {"raw_candidates": []}


def node_build_queries_llm(state: FetchState, runtime: Runtime[OperonContext]) -> dict:

    runtime.context.log.query("Building queries with LLM...")

    if not state["new_articles"]:
        runtime.context.log.info(
            "No accepted articles in this wave, skipping LLM query generation."
        )
        return {"next_queries": state["next_queries"]}

    new_queries = generate_llm_queries(
        context=runtime.context.context_prompt,
        query_prompt=runtime.context.query_prompt,
        llm=runtime.context.llm,
        accepted_articles=state["new_articles"],
        seen_queries=state["seen_queries"],
        n_queries=3,
    )
    runtime.context.log.query(f"Generated {len(new_queries)}")
    runtime.context.log.query(f"New Queries : {new_queries}")

    return {"next_queries": state["next_queries"] + new_queries}


def node_download(state: FetchState, runtime: Runtime[OperonContext]) -> dict:
    """Download both PDF and XML assets for filtered articles."""
    updated = []
    for art in state["new_articles"]:
        if not art.get("pmcid"):
            art["status"] = "no_content"
            updated.append(art)
            continue

        assets = download_pmc_assets.invoke(
            {
                "pmid": art["pmid"],
                "pmcid": art["pmcid"],
                "doi": art.get("doi"),
            }
        )
        art["pdf_path"] = assets["pdf_path"]
        art["xml_path"] = assets["xml_path"]

        if art["pdf_path"] or art["xml_path"]:
            art["status"] = "pending_parse"
            runtime.context.log.search(
                f"[Download] {art['pmid']} -> PDF: {bool(art['pdf_path'])} | XML: {bool(art['xml_path'])}"
            )
        else:
            art["status"] = "no_content"
            runtime.context.log.search("Unable to download assets for {art['pmid']}")

        updated.append(art)

    return {"new_articles": updated}


# --- CONDITIONNAL NODES -------------------------------


def route_after_filter(state: FetchState, runtime: Runtime[OperonContext]) -> str:
    """Decide to continue download of not"""
    if len(state["new_articles"]) > 0:
        return "read"
    if len(state["next_queries"]) > 0 and state["n_iter"] < state["max_iter"]:
        runtime.context.log.info("0 new articles, trying next queued query...")
        return "search"
    runtime.context.log.info("No new articles, trying next queued query...")
    return "end"


def route_after_indexing(state: FetchState, runtime: Runtime[OperonContext]) -> str:
    """Decide to query new articles or not"""
    if state["n_iter"] == state["max_iter"]:
        runtime.context.log.info("max_iter reached")
        return "end"
    return "build_queries"


def route_after_building_queries(
    state: FetchState, runtime: Runtime[OperonContext]
) -> str:
    """Decide to restart querying of not accroding
    to the query number"""
    if len(state["next_queries"]) == 0:
        runtime.context.log.info("No queries in the stack. Stopping...")
        return "end"
    else:
        runtime.context.log.info(
            f"[Continue] Restart query for iter {state['n_iter'] + 1}/{state['max_iter']}..."
        )
        return "query"
