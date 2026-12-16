import re
from pathlib import Path

from src.library.storage import _load_json_database


def _escape_bibtex(text: str) -> str:
    """Format caracters for good BibTex integration"""
    if not text:
        return ""
    replacements = {
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
    for char, esc in replacements.items():
        text = text.replace(char, esc)
    return re.sub(r"\s+", " ", text).strip()


def _make_citekey(art: dict) -> str:
    """Generates a clean BibTex key for an article wit deterministic value"""
    year = art.get("year") or "nd"
    raw_id = str(art.get("pmid") or art.get("doi") or "unknown")
    clean_id = re.sub(r"[^a-zA-Z0-9]", "", raw_id)[:16]
    return f"operon_{clean_id}_{year}"


def export_to_bibtex(
    index_path: Path,
    output_path: Path,
    min_score: int = 3,
) -> tuple[int, Path]:
    """
    Export retained articles from index.json into .bib file
    """
    index = _load_json_database(index_path)

    # Sort by decreasing order and year
    articles = sorted(
        index.values(),
        key=lambda a: (
            a.get("evaluation", {}).get("score", 0),
            a.get("year") or 0,
        ),
        reverse=True,
    )

    entries: list[str] = []
    for art in articles:
        eval_data = art.get("evaluation") or {}
        score = eval_data.get("score", 0)
        if score < min_score:
            continue

        citekey = _make_citekey(art)
        title = _escape_bibtex(art.get("title") or "Untitled")
        abstract = _escape_bibtex(art.get("abstract") or "")
        year = art.get("year")
        doi = (art.get("doi") or "").strip()
        pmid = str(art.get("pmid") or "").strip()
        keywords = eval_data.get("keywords") or []
        reasoning = _escape_bibtex(eval_data.get("reasoning") or "")

        fields = [
            f"  title = {{{{{title}}}}}",
        ]
        if year:
            fields.append(f"  year = {{{year}}}")
        if doi:
            fields.append(f"  doi = {{{doi}}}")
        if pmid and not pmid.startswith("W"):
            fields.append(f"  pmid = {{{pmid}}}")
        if abstract:
            fields.append(f"  abstract = {{{abstract}}}")
        if keywords:
            kw_str = ", ".join(_escape_bibtex(k) for k in keywords)
            fields.append(f"  keywords = {{{kw_str}}}")

        # Inject article score and Operon reasonning into Zotero note
        note_parts = [f"Operon Score: {score}/5"]
        if reasoning:
            note_parts.append(f"Reasoning: {reasoning}")
        fields.append(f"  note = {{{' | '.join(note_parts)}}}")

        entry = f"@article{{{citekey},\n" + ",\n".join(fields) + "\n}"
        entries.append(entry)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "\n\n".join(entries) + ("\n" if entries else ""), encoding="utf-8"
    )
    return len(entries), output_path
