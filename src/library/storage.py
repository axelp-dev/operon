"""
Operon library storage manager
JSON <-> LangGraph managing functions
"""

import json
from pathlib import Path

from src.library.state import ArticleMeta


def _load_json_database(db_path: Path) -> dict:
    """Load json database from given path"""
    data_dir = db_path.parent
    data_dir.mkdir(parents=True, exist_ok=True)
    index = {}
    if db_path.exists():
        index = json.loads(db_path.read_text(encoding="utf-8"))
    return index


def get_min_scored_articles(
    index: dict, min_score: int, max_articles: int
) -> list[ArticleMeta]:
    """
    Fetch current library and return all stored articles
    with art[score] >= min_score. Select the most
    max_articles number of them.
    """
    selected_articles: list[ArticleMeta] = []
    # --- Parse index library ---
    for raw_art in index.values():
        evaluation = raw_art.get("evaluation")
        if evaluation and evaluation.get("score", 0) >= min_score:
            # Create ArticleMeta & save article for return
            art: ArticleMeta = ArticleMeta.model_validate(raw_art)
            selected_articles.append(art)

    # --- Cut too long result ---
    selected_articles.sort(
        key=lambda art: art.evaluation.score if art.evaluation else 0, reverse=True
    )
    return selected_articles[:max_articles]


def get_corpus_summary(index_path: Path, history_path: Path, runs_path: Path) -> dict:
    """Process statistics on current library for CLI output"""
    # Load JSON data
    index = _load_json_database(index_path)
    history = _load_json_database(history_path)
    runs = (
        json.loads(runs_path.read_text(encoding="utf-8")) if runs_path.exists() else []
    )

    score_counts = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0, 0: 0}
    pending_dl = 0
    downloaded = 0

    # Process stats
    for art in index.values():
        sc = art.get("evaluation", {}).get("score")
        if sc in score_counts:
            score_counts[sc] += 1
        status = art.get("status", "")
        if status == "accepted_pending_download":
            pending_dl += 1
        elif status == "pending_parse":
            downloaded += 1

    for art in history.values():
        sc = art.get("evaluation", {}).get("score")
        if sc in score_counts:
            score_counts[sc] += 1

    # Sort articles by score and year
    ranked = sorted(
        index.values(),
        key=lambda a: (
            a.get("evaluation", {}).get("score", 0),
            a.get("year") or 0,
        ),
        reverse=True,
    )

    if len(runs) == 0:
        recent_runs = []
    else:
        recent_runs = list(runs.values())[-5:]

    return {
        "accepted_total": len(index),
        "rejected_total": len(history),
        "score_counts": score_counts,
        "pending_download": pending_dl,
        "downloaded": downloaded,
        "top_articles": ranked,
        "recent_runs": recent_runs,
    }
