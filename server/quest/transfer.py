"""Normalize a QuestDay export before it replaces the local state."""

from __future__ import annotations

import json

from pydantic import ValidationError

from .models import AppState

_IMPORT_LIMIT = 8_000_000
_MARKERS = (
    "player",
    "tasks",
    "rewards",
    "penalties",
    "penalty_records",
    "penaltyRecords",
    "events",
    "reviews",
)


def prepare_import(payload: object) -> AppState:
    """Accept the settings-page export and the on-disk state file."""
    if not isinstance(payload, dict):
        raise ValueError("这份文件不是 QuestDay 数据。")
    encoded = json.dumps(payload, ensure_ascii=False)
    if len(encoded.encode("utf-8")) > _IMPORT_LIMIT:
        raise ValueError("导入文件超过 8MB。")
    data = dict(payload)
    if not any(key in data for key in _MARKERS):
        raise ValueError("文件里没有 QuestDay 的任务或旅人数据。")
    version = data.get("schema_version", data.get("schemaVersion", 1))
    if isinstance(version, bool) or not isinstance(version, int) or version != 1:
        raise ValueError("只能导入 v1 的 QuestDay 数据。")
    data.pop("exported_at", None)
    data.pop("exportedAt", None)
    events = data.get("events")
    if isinstance(events, list):
        fixed = []
        for item in events:
            if isinstance(item, dict) and "entity_id" not in item and "entityId" not in item:
                item = {**item, "entityId": ""}
            fixed.append(item)
        data["events"] = fixed
    if "settings" not in data and isinstance(data.get("player"), dict):
        nickname = data["player"].get("nickname")
        if isinstance(nickname, str) and nickname.strip():
            data["settings"] = {"nickname": nickname.strip()[:30]}
    try:
        return AppState.model_validate(data)
    except ValidationError as exc:
        error = exc.errors()[0]
        location = ".".join(str(part) for part in error.get("loc", ()))
        detail = str(error.get("msg") or "").removeprefix("Value error, ")
        if location and detail:
            message = f"导入数据无法识别：{location}。{detail}"
        elif detail:
            message = f"导入数据无法识别。{detail}"
        else:
            message = "这份 JSON 不是可导入的 QuestDay 数据。"
        raise ValueError(message) from exc


