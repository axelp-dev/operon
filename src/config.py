from dataclasses import dataclass
from pathlib import Path

from langchain_ollama import ChatOllama

from src.logger import OperonLogger
from src.models import build_llm
from src.profiles import load_runtime_config


@dataclass(frozen=True)
class SearchConfig:
    max_results: int
    max_iter: int
    min_score: int
    stop_keywords: list[str]
    seed_queries: list[str]


@dataclass(frozen=True)
class SnowballConfig:
    min_score: int
    min_refs: int
    max_selected: int


@dataclass(frozen=True)
class OperonContext:
    """Immutable execution context injected in all LangGraph nodes"""

    profile_name: str
    data_dir: Path
    context_prompt: str
    evaluation_prompt: str
    query_prompt: str
    llm: ChatOllama
    model_name: str
    log: OperonLogger
    search: SearchConfig
    snowball: SnowballConfig

    @property
    def index_path(self) -> Path:
        return self.data_dir / "index.json"

    @property
    def history_path(self) -> Path:
        return self.data_dir / "history.json"

    @property
    def log_path(self) -> Path:
        return self.data_dir / "operon.log"

    @property
    def runs_saves(self) -> Path:
        return self.data_dir / "runs.json"


def load_operon_context(
    profile_override: str | None = None, max_iter: int | None = None
) -> OperonContext:
    """Load Operon context from TOML file using given profile"""

    # Load profile & config
    _, global_cfg, profile_cfg, folder = load_runtime_config(profile_override)
    if max_iter == None:
        max_iter = int(profile_cfg["search"]["max_iter"])

    search_config = SearchConfig(
        max_results=profile_cfg["search"]["max_results"],
        max_iter=max_iter,
        min_score=profile_cfg["search"]["min_score"],
        stop_keywords=profile_cfg["search"]["stop_keywords"],
        seed_queries=profile_cfg["search"]["seed_queries"],
    )

    snowball_config = SnowballConfig(
        min_score=profile_cfg["snowball"]["min_score"],
        min_refs=profile_cfg["snowball"]["min_refs"],
        max_selected=profile_cfg["snowball"]["max_selected"],
    )

    # Init Ollama model
    llm = build_llm(
        base_url=global_cfg["llm"]["base_url"],
        model=global_cfg["llm"]["model"],
    )

    # Init logger
    log = OperonLogger()
    log.setup(log_file=folder / "operon.log")
    config = OperonContext(
        profile_name=profile_cfg["project"]["name"],
        data_dir=folder,
        context_prompt=profile_cfg["prompt"]["context"],
        evaluation_prompt=profile_cfg["prompt"].get("evaluation", ""),
        query_prompt=profile_cfg["prompt"].get("query_generation", ""),  # <-- ajouté
        llm=llm,
        model_name=global_cfg["llm"]["model"],
        log=log,
        search=search_config,
        snowball=snowball_config,
    )

    return config
