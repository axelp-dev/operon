import argparse
import tomllib
from pathlib import Path

from src.config import load_operon_context
from src.library.graphs import build_search_graph, build_snowball_graph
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

    # Build graph
    fetch_graph = build_search_graph()
    fetch_graph.invoke(
        {
            "next_queries": [ctx.search.seed_queries[0]],
            "seen_queries": [],
            "raw_candidates": [],
            "new_articles": [],
            "rejected_articles": [],
            "n_iter": 1,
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
        },
        context=ctx,
    )


def cmd_library_download(args: argparse.Namespace) -> None:
    print(f"[DOWNLOAD] config={args.config} | min_score={args.min_score}")


def cmd_library_status(args: argparse.Namespace) -> None:
    print(f"[STATUS] Résumé de data/index.json et data/history.json pour {args.config}")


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
