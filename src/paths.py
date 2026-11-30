"""Worktree-safe path resolution for tracked sibling keycap repositories."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

ENV_VAR_MAP = {
    "keycap_playground_web": "KEYCAP_PLAYGROUND_WEB_DIR",
    "sculpt-keycaps": "SCULPT_KEYCAPS_DIR",
    "z-butt": "Z_BUTT_DIR",
}


def get_repo_path(repo_name: str, root_dir: Path | None = None) -> Path:
    """Resolve the local path for a tracked external keycap repository.

    Resolution order:
    1. Environment variable override (from ``ENV_VAR_MAP`` or ``<NAME>_DIR``).
    2. Local junction under ``<root_dir>/repos/<repo_name>``.
    3. Sibling directory under ``<root_dir>/../<repo_name>``.
    """
    env_var = ENV_VAR_MAP.get(repo_name) or f"{repo_name.upper().replace('-', '_')}_DIR"
    env_val = os.environ.get(env_var)
    if env_val:
        env_path = Path(env_val)
        if env_path.exists():
            return env_path.resolve()
        raise FileNotFoundError(
            f"Environment variable {env_var} points to non-existent path: {env_val}"
        )

    base = Path(root_dir).resolve() if root_dir is not None else ROOT_DIR

    junction_path = base / "repos" / repo_name
    if junction_path.exists():
        return junction_path

    sibling_path = base.parent / repo_name
    if sibling_path.exists():
        return sibling_path

    raise FileNotFoundError(
        f"Could not locate '{repo_name}'. Run 'scripts/setup_repos.ps1' or set {env_var}."
    )


def keycap_playground_web_dir() -> Path:
    """Return the resolved path to keycap_playground_web."""
    return get_repo_path("keycap_playground_web")


def sculpt_keycaps_dir() -> Path:
    """Return the resolved path to sculpt-keycaps."""
    return get_repo_path("sculpt-keycaps")


def z_butt_dir() -> Path:
    """Return the resolved path to z-butt."""
    return get_repo_path("z-butt")
