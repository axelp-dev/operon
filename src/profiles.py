import os
import subprocess
import tempfile
import tomllib
from pathlib import Path

PROFILES_DIR = Path("data/profiles")
ACTIVE_FILE = Path("data/.active_profile")
GLOBAL_CONFIG_PATH = Path.home() / ".config/operon/config.toml"

PROFILE_TEMPLATE = """# Profil de recherche Operon : {name}

[project]
name = "{name}"
description = "Description courte du projet"

[prompt]
context = \"\"\"
You are a scientific literature triage assistant.
Score 0-5 based on relevance to this research topic.
\"\"\"

[search]
max_results = 15
max_iter = 5
min_score = 3
seed_queries = [
    "(TITLE:keyword1 OR TITLE:keyword2) AND (human OR genomic)"
]
stop_keywords = [
    "human"
]

[snowball]
min_score = 4
min_refs = 2
max_selected = 15
"""


def list_profiles() -> list[str]:
    """List avalaible profiles in data/profiles/*.toml"""
    if not PROFILES_DIR.exists():
        return []
    return sorted(p.stem for p in PROFILES_DIR.glob("*.toml"))


def get_active_profile() -> str | None:
    """Get active profiles selected in data/.active_profile"""
    if ACTIVE_FILE.exists():
        name = ACTIVE_FILE.read_text(encoding="utf-8").strip()
        if (PROFILES_DIR / f"{name}.toml").exists():
            return name
    return None


def use_profile(name: str) -> Path:
    """Edit selected profile in data/.active_profile"""
    toml_path = PROFILES_DIR / f"{name}.toml"
    if not toml_path.exists():
        raise FileNotFoundError(f"Profile '{name}' untraceable in {PROFILES_DIR}")
    ACTIVE_FILE.parent.mkdir(parents=True, exist_ok=True)
    ACTIVE_FILE.write_text(name, encoding="utf-8")
    return toml_path


def init_profile(name: str) -> Path:
    """Init profile using previous template & create db folders"""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    target_toml = PROFILES_DIR / f"{name}.toml"
    if target_toml.exists():
        raise FileExistsError(f"Profile '{name}' already exists ({target_toml}).")

    editor = os.environ.get("EDITOR", "vim")

    with tempfile.NamedTemporaryFile(
        "w+", suffix=".toml", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(PROFILE_TEMPLATE.format(name=name))
        tmp_path = Path(tmp.name)

    try:
        while True:
            subprocess.run([editor, str(tmp_path)], check=True)
            raw_content = tmp_path.read_text(encoding="utf-8")
            try:
                tomllib.loads(raw_content)  # Syntax validation
                break
            except tomllib.TOMLDecodeError as err:
                ans = input(f"Synta error in TOML ({err}). Re-open editor ? [O/n] ")
                if ans.lower() == "n":
                    raise RuntimeError("Profile creation aborted") from err

        # Writing TOML file and create minimal folders for project
        target_toml.write_text(raw_content, encoding="utf-8")
        project_dir = Path("data") / name
        (project_dir / "pdf").mkdir(parents=True, exist_ok=True)
        (project_dir / "xml").mkdir(parents=True, exist_ok=True)
        for db_file in ("index.json", "history.json"):
            db_path = project_dir / db_file
            if not db_path.exists():
                db_path.write_text("{}", encoding="utf-8")

        use_profile(name)
        return target_toml
    finally:
        tmp_path.unlink(missing_ok=True)


def load_runtime_config(
    profile_override: str | None = None,
) -> tuple[str, dict, dict, Path]:
    """Return (profile_name, global_cfg, profile_cfg, project_data_dir)."""
    name = profile_override or get_active_profile()
    if not name:
        raise RuntimeError(
            "No active profile. Launch 'operon profile init <name>' or 'operon profile use <name'."
        )

    profile_cfg = tomllib.loads(
        (PROFILES_DIR / f"{name}.toml").read_text(encoding="utf-8")
    )
    global_cfg = (
        tomllib.loads(GLOBAL_CONFIG_PATH.read_text(encoding="utf-8"))
        if GLOBAL_CONFIG_PATH.exists()
        else {"llm": {"base_url": "http://localhost:11434", "model": "qwen2.5:3b"}}
    )
    return name, global_cfg, profile_cfg, Path("data") / name
