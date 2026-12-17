import argparse
import tomllib
from pathlib import Path

from src.config import load_operon_context
from src.library.graphs import build_search_graph, build_snowball_graph
from src.library.storage import get_corpus_summary
from src.profiles import *

# --- LOAD CONFIG -------------------------------
# Load tool config using operon.toml file &
# ~/.config/operon/profile.toml one


def read_config(config_path: Path) -> dict:
    """Return dict typed config from .toml filepath"""
    with config_path.open("rb") as file:
        return tomllib.load(file)


PROFILE_DEFAULT = "~/.config/operon/profiles.toml"
CONFIG_DEFAULT = "./operon.toml"

# =====================================================================
#                           HANDLERS
# =====================================================================


def cmd_profile_list(args: argparse.Namespace) -> None:
    profiles = list_profiles()
    if not profiles:
        print(
            "None found profiles in data/profiles/. Launch 'operon profile init <nom>'."
        )
        return

    active_p = get_active_profile()
    pad = max(len(p) for p in profiles)

    # ANSI codes
    BOLD = "\033[1m"
    CYAN = "\033[36m"
    RESET = "\033[0m"

    for p in profiles:
        repo_path = Path("data") / p
        if p == active_p:
            print(f"{BOLD}{CYAN}(*) {p:<{pad}} -> {repo_path}/{RESET}")
        else:
            print(f"( ) {p:<{pad}} -> {repo_path}/")


def cmd_library_search(args: argparse.Namespace) -> None:
    # Init OperonConfig
    ctx = load_operon_context(profile_override=args.profile, max_iter=args.max_iter)
    # Get init query
    init_queries = [args.query] if args.query else list(ctx.search.seed_queries)

    # Build graph
    fetch_graph = build_search_graph()
    fetch_graph.invoke(
        {
            "next_queries": init_queries,
            "seen_queries": [],
            "raw_candidates": [],
            "new_articles": [],
            "rejected_articles": [],
            "n_iter": 0,
            "max_iter": ctx.search.max_iter,
        },
        context=ctx,
    )


def cmd_library_snowball(args: argparse.Namespace) -> None:
    print(
        f"[SNOWBALL] config={args.config} | profile={args.profile} | min_refs={args.min_refs}"
    )
    # Init OperonConfig
    ctx = load_operon_context(profile_override=args.profile)

    # Build graph
    snowball_graph = build_snowball_graph()
    snowball_graph.invoke(
        {
            "raw_candidates": [],
            "new_articles": [],
            "rejected_articles": [],
            "selected_articles": [],
            "raw_references": [],
            "next_queries": [],
            "seen_queries": [],
        },
        context=ctx,
    )


def cmd_library_download(args: argparse.Namespace) -> None:
    print(f"[DOWNLOAD] config={args.config} | min_score={args.min_score}")


def cmd_library_status(args: argparse.Namespace) -> None:
    ctx = load_operon_context(profile_override=args.profile)
    stats = get_corpus_summary(ctx.index_path, ctx.history_path, ctx.runs_saves)

    BOLD, CYAN, GREEN, YELLOW, DIM, RESET = (
        "\033[1m",
        "\033[36m",
        "\033[32m",
        "\033[33m",
        "\033[2m",
        "\033[0m",
    )

    print(f"\n{BOLD}{CYAN}=== OPERON CORPUS STATUS : {ctx.profile_name} ==={RESET}")
    print(f"Folder   : {ctx.data_dir}/")
    print(
        f"Articles  : {GREEN}{stats['accepted_total']} accepted{RESET} (index.json) | "
        f"{DIM}{stats['rejected_total']} rejected (history.json){RESET}"
    )
    print(
        f"Assets    : {stats['downloaded']} downloaded | "
        f"{stats['pending_download']} pending download"
    )

    sc = stats["score_counts"]
    print(
        f"Scores    : [5★: {sc[5]}]  [4★: {sc[4]}]  [3★: {sc[3]}]  "
        f"{DIM}[2: {sc[2]} | 1: {sc[1]} | 0: {sc[0]}]{RESET}"
    )

    # --- Historique récent des runs ---
    print(f"\n{BOLD}Last runs :{RESET}")
    if not stats["recent_runs"]:
        print(f"  {DIM}None runs recorded for this profile.{RESET}")
    else:
        for r in stats["recent_runs"]:
            if r["candidated_evaluated"] != 0:
                yield_pct = (r["accepted"] / r["candidated_evaluated"]) * 100
            else:
                yield_pct = 0
            print(
                f"  • {r['timestamp']} | {r['command']:<8} | {r['model']:<12} | "
                f"+{r['accepted']} kept / {r['candidated_evaluated']} eval ({yield_pct:.2f}%)"
            )

    # --- Top N articles ---
    print(f"\n{BOLD}Top {min(args.top, len(stats['top_articles']))} articles :{RESET}")
    for art in stats["top_articles"][: args.top]:
        score = art.get("evaluation", {}).get("score", "?")
        year = art.get("year") or "----"
        title = (art["title"][:50] + "…") if len(art["title"]) > 73 else art["title"]
        print(f"  [{score}/5] ({year}) {art['pmid']:<10} {title}")

    # --- Conseil heuristique de pilotage ---
    high_seeds = sc[5] + sc[4]
    last_run = stats["recent_runs"][-1] if stats["recent_runs"] else None
    print(f"\n{BOLD}{YELLOW}Conseil pilotage :{RESET} ", end="")
    if high_seeds < 10:
        print("Peak kernel (<10 articles ≥ 4/5) -> launch 'operon library search'.")
    elif last_run and last_run["command"] == "search" and yield_pct < 15.0:
        print("Search saturated (<15% yield) -> try 'operon library snowball'.")
    elif last_run and last_run["command"] == "snowball" and last_run["accepted"] == 0:
        print(
            "Snowball saturated (0 new article) -> launch 'operon library download' or try a new 'search'"
        )
    else:
        print(
            f"Healthy corpus ({high_seeds} seeds ≥ 4/5) -> ready for 'snowball' or 'download'."
        )
    print()


def cmd_library_export(args: argparse.Namespace) -> None:
    from src.library.export import export_to_bibtex

    ctx = load_operon_context(profile_override=args.profile)
    out_path = args.output or (ctx.data_dir / "library.bib")
    count, saved_path = export_to_bibtex(
        index_path=ctx.index_path,
        output_path=out_path,
        min_score=args.min_score,
    )
    print(
        f"[EXPORT] {count} articles (score ≥ {args.min_score}) exported -> {saved_path}"
    )


def cmd_not_implemented(args: argparse.Namespace) -> None:
    print(f"Module '{args.command}' prévu dans la roadmap, pas encore implémenté.")


# =====================================================================
# PARSER BUILDER
# =====================================================================


def build_parser() -> argparse.ArgumentParser:
    # --- PARENT PARSER ---
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-c",
        "--config",
        type=Path,
        default=Path(CONFIG_DEFAULT),
        help=f"Config file for the study (default: {CONFIG_DEFAULT})",
    )
    common.add_argument(
        "-p",
        "--profile",
        type=str,
        default=None,
        help="Override distant machine profile (ex: local-dev, prod-gpu)",
    )
    parser = argparse.ArgumentParser(
        prog="operon",
        description="Operon Scientific Research Assistant",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- PROFILE (Manage local environment) ---
    profile_p = subparsers.add_parser(
        "profile",
        help="Manage LLM profiles (local / Tailscale)",
    )
    profile_sub = profile_p.add_subparsers(dest="profile_cmd", required=True)

    prof_init = profile_sub.add_parser(
        "init", help="Create & Edit new reasearch profile"
    )
    prof_init.add_argument(
        "name", type=str, help="Project identifiant (ex: madagascar-popgen)"
    )
    prof_init.set_defaults(
        func=lambda a: print(f"Profile generated : {init_profile(a.name)}")
    )

    prof_list = profile_sub.add_parser("list", help="List all avalaible profiles")
    prof_list.set_defaults(func=cmd_profile_list)

    prof_use = profile_sub.add_parser("use", help="Select active profile")
    prof_use.add_argument("name", type=str, help="Profile name to active")
    prof_use.set_defaults(
        func=lambda a: print(f"Profil actif : {use_profile(a.name).stem}")
    )

    # --- LIBRARY (Module 1 : Search, Snwoball, Download, State) ---
    lib_p = subparsers.add_parser("library", help="Biblio exploration")
    lib_sub = lib_p.add_subparsers(dest="library_cmd", required=True)

    # operon library search
    lib_search = lib_sub.add_parser(
        "search", parents=[common], help="Launch cyclic search (search_graph)"
    )
    lib_search.add_argument(
        "--max-iter", type=int, default=None, help="Override MAX_ITER of TOML file"
    )
    lib_search.add_argument(
        "--query",
        "-q",
        type=str,
        default=None,
        help="Custom seed query to start from (overrides profile seed_queries)",
    )
    lib_search.set_defaults(func=cmd_library_search)

    # operon library snowball
    lib_snowball = lib_sub.add_parser(
        "snowball", parents=[common], help="Explore co-citations (snowball_graph)"
    )
    lib_snowball.add_argument(
        "--min-score", type=int, default=None, help="Override min_score of TOML"
    )
    lib_snowball.add_argument(
        "--min-refs", type=int, default=None, help="Override min_refs of TOML"
    )
    lib_snowball.set_defaults(func=cmd_library_snowball)

    # operon library download
    lib_dl = lib_sub.add_parser(
        "download",
        parents=[common],
        help="Download retained XML / PDF articles content",
    )
    lib_dl.add_argument(
        "--min-score",
        type=int,
        default=3,
        help="Minimum score for download (default: 3)",
    )
    lib_dl.set_defaults(func=cmd_library_download)

    # operon library status
    lib_status = lib_sub.add_parser(
        "status", parents=[common], help="Display corpus state (index + history)"
    )
    lib_status.add_argument(
        "--top",
        type=int,
        default=10,
        help="Best scored articles number to show",
    )
    lib_status.set_defaults(func=cmd_library_status)

    # operon library export
    lib_export = lib_sub.add_parser(
        "export", parents=[common], help="Export retained articles to BibTeX (.bib)"
    )
    lib_export.add_argument(
        "--min-score",
        type=int,
        default=3,
        help="Minimum score to export (default: 3)",
    )
    lib_export.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output .bib path (default: data/<profile>/library.bib)",
    )
    lib_export.set_defaults(func=cmd_library_export)

    # --- 4. INGEST & SYNTH ---
    ingest_p = subparsers.add_parser(
        "ingest",
        parents=[common],
        help="[Planifié] Extract XML / PDF into vectorial basis",
    )
    ingest_p.set_defaults(func=cmd_not_implemented)

    synth_p = subparsers.add_parser(
        "synth",
        parents=[common],
        help="[Planifié] Show recommenced profiles & experiments",
    )
    synth_p.set_defaults(func=cmd_not_implemented)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
