from __future__ import annotations

import json
import os
import shutil
import threading
from datetime import date, datetime
from pathlib import Path
from typing import Callable, TypeVar

from .defaults import create_default_state
from .models import ActivityEvent, AppState, DailyReview

T = TypeVar("T")


class FileRepository:
    """Single-process JSON repository with atomic snapshot replacement."""

    def __init__(self, data_dir: Path, backup_limit: int = 10) -> None:
        self.data_dir = data_dir.resolve()
        self.state_path = self.data_dir / "state.json"
        self.events_dir = self.data_dir / "events"
        self.reviews_dir = self.data_dir / "reviews"
        self.ai_dir = self.data_dir / "ai"
        self.backups_dir = self.data_dir / "backups"
        self.backup_limit = backup_limit
        self._lock = threading.RLock()
        self._prepare()

    def _prepare(self) -> None:
        for directory in (
            self.data_dir,
            self.events_dir,
            self.reviews_dir,
            self.ai_dir,
            self.backups_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        if not self.state_path.exists():
            self._atomic_write_json(self.state_path, self._dump_state(create_default_state()))

    @staticmethod
    def _dump_state(state: AppState) -> dict[str, object]:
        return state.model_dump(mode="json", by_alias=False)

    @staticmethod
    def _atomic_write_text(path: Path, content: str) -> None:
        temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def _atomic_write_json(self, path: Path, payload: object) -> None:
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        self._atomic_write_text(path, content)

    def load(self) -> AppState:
        with self._lock:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
            return AppState.model_validate(raw)

    def mutate(
        self,
        operation: Callable[[AppState], tuple[T, list[ActivityEvent]]],
    ) -> T:
        with self._lock:
            state = self.load()
            result, new_events = operation(state)
            state.updated_at = datetime.now().astimezone()
            self._atomic_write_json(self.state_path, self._dump_state(state))
            self._append_events(new_events)
            return result

    def replace(self, state: AppState, *, create_backup: bool = True) -> AppState:
        with self._lock:
            if create_backup and self.state_path.exists():
                self.create_backup("before-import")
            state.updated_at = datetime.now().astimezone()
            self._atomic_write_json(self.state_path, self._dump_state(state))
            return state

    def _append_events(self, events: list[ActivityEvent]) -> None:
        grouped: dict[str, list[ActivityEvent]] = {}
        for event in events:
            grouped.setdefault(event.occurred_at.strftime("%Y-%m"), []).append(event)
        for month, items in grouped.items():
            path = self.events_dir / f"{month}.jsonl"
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                for item in items:
                    payload = item.model_dump(mode="json", by_alias=False)
                    handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())

    def write_review_markdown(self, review: DailyReview) -> Path:
        path = self.reviews_dir / f"{review.date.isoformat()}.md"
        content = (
            f"# QuestDay 每日复盘 · {review.date.isoformat()}\n\n"
            f"更新时间：{review.updated_at.isoformat()}\n\n"
            f"## 做得好的事\n\n{review.wins or '（未填写）'}\n\n"
            f"## 遇到的阻碍\n\n{review.blockers or '（未填写）'}\n\n"
            f"## 明日重点\n\n{review.tomorrow_focus or '（未填写）'}\n\n"
            f"## 其他记录\n\n{review.notes or '（未填写）'}\n"
        )
        with self._lock:
            self._atomic_write_text(path, content)
        return path

    def write_ai_context(self, content: str) -> Path:
        path = self.ai_dir / "context.md"
        with self._lock:
            self._atomic_write_text(path, content)
        return path

    def read_ai_context(self) -> str | None:
        path = self.ai_dir / "context.md"
        return path.read_text(encoding="utf-8") if path.exists() else None

    def create_backup(self, label: str = "manual") -> Path:
        with self._lock:
            stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
            safe_label = "".join(ch for ch in label if ch.isalnum() or ch in "-_") or "backup"
            target = self.backups_dir / f"state-{stamp}-{safe_label}.json"
            shutil.copy2(self.state_path, target)
            backups = sorted(self.backups_dir.glob("state-*.json"), reverse=True)
            for expired in backups[self.backup_limit :]:
                expired.unlink(missing_ok=True)
            return target

    def info(self) -> dict[str, object]:
        state = self.load()
        backups = list(self.backups_dir.glob("state-*.json"))
        return {
            "dataDirectory": str(self.data_dir),
            "stateFile": str(self.state_path),
            "schemaVersion": state.schema_version,
            "updatedAt": state.updated_at.isoformat(),
            "sizeBytes": sum(
                path.stat().st_size for path in self.data_dir.rglob("*") if path.is_file()
            ),
            "backupCount": len(backups),
        }

    def reset(self) -> AppState:
        with self._lock:
            self.create_backup("before-reset")
            state = create_default_state()
            self._atomic_write_json(self.state_path, self._dump_state(state))
            return state

    def validate_import(self, payload: object) -> AppState:
        return AppState.model_validate(payload)

    def export_payload(self) -> dict[str, object]:
        return self._dump_state(self.load())
