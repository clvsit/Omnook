from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    project_root: Path
    data_dir: Path
    frontend_dist: Path
    backup_limit: int = 10


def _maybe_migrate_legacy_data(project_root: Path, data_dir: Path) -> None:
    """Copy planTodo/data into data/questday once if the new dir is empty."""
    legacy = project_root / "planTodo" / "data"
    marker = data_dir / "state.json"
    legacy_state = legacy / "state.json"
    if marker.exists() or not legacy_state.exists():
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in ("state.json", "events", "reviews", "ai", "backups"):
        src = legacy / name
        dest = data_dir / name
        if not src.exists() or dest.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dest)
        else:
            shutil.copy2(src, dest)


def get_settings() -> Settings:
    project_root = Path(__file__).resolve().parents[2]
    configured_data_dir = os.environ.get("QUESTDAY_DATA_DIR")
    data_dir = (
        Path(configured_data_dir).expanduser().resolve()
        if configured_data_dir
        else project_root / "data" / "questday"
    )
    _maybe_migrate_legacy_data(project_root, data_dir)
    return Settings(
        project_root=project_root,
        data_dir=data_dir,
        frontend_dist=project_root / "dist",
    )
