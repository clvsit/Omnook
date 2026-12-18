"""音频播放库的扫描与播放统计。"""

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
from typing import BinaryIO
from datetime import datetime

from config import AUDIO_DIR, AUDIO_EXTENSIONS, AUDIO_INFO_FILE
from services.storage import UPLOAD_MAX_FILE_SIZE, copyfileobj_limited, path_lock, read_json_file, write_json_file
from services.video import extract_author, extract_title


def _empty_audio_info() -> dict:
    return {"categories": [], "audios": [], "updatedAt": None}


def _read_audio_info_unlocked() -> dict:
    if not AUDIO_INFO_FILE.exists():
        return _empty_audio_info()
    data = read_json_file(AUDIO_INFO_FILE, None)
    if not isinstance(data, dict) or not isinstance(data.get("audios"), list):
        raise OSError("音频资料读取失败，已停止写入")
    data.setdefault("audios", [])
    categories = dict.fromkeys(data.get("categories", []))
    for item in data["audios"]:
        name = item.get("fileName", "")
        if not item.get("title"):
            item["title"] = extract_title(name) or name
        if "author" not in item:
            item["author"] = extract_author(name)
        item["category"] = (item.get("category") or "").strip()
        if item["category"]:
            categories[item["category"]] = None
        item.setdefault("tags", [])
    data["categories"] = list(categories)
    return data


def read_audio_info() -> dict:
    with path_lock(AUDIO_INFO_FILE):
        return _read_audio_info_unlocked()


def listening_state(data):
    tracks = data["audios"]
    state = {
        "favorites": [a["fileName"] for a in tracks if a.get("favorite")],
        "progress": {a["fileName"]: a["resume"] for a in tracks if a.get("resume")},
    }
    state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    return state


def update_listening(change):
    with path_lock(AUDIO_INFO_FILE):
        data = _read_audio_info_unlocked()
        track = next((a for a in data["audios"] if a["fileName"] == change.fileName), None)
        if track is None:
            raise KeyError(change.fileName)
        if change.favorite is not None:
            track["favorite"] = change.favorite
        if change.resume is not None:
            track["resume"] = change.resume.model_dump()
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(AUDIO_INFO_FILE, data)


def import_listening(legacy):
    with path_lock(AUDIO_INFO_FILE):
        data = _read_audio_info_unlocked()
        favorites = set(legacy.favorites)
        for track in data["audios"]:
            name = track["fileName"]
            # Explicit false and zero positions must survive imports from older devices.
            if name in favorites:
                track.setdefault("favorite", True)
            if name in legacy.progress:
                track.setdefault("resume", legacy.progress[name].model_dump())
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(AUDIO_INFO_FILE, data)
        return listening_state(data)


def scan_and_update(*, uploaded: dict | None = None) -> dict:
    """扫描 data/audios，保留已经记录的收听统计。"""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with path_lock(AUDIO_INFO_FILE):
        try:
            files = os.listdir(AUDIO_DIR)
        except OSError as exc:
            raise OSError(f"读取音频目录失败: {exc}") from exc

        audio_files = sorted(
            (
                file_name
                for file_name in files
                if (AUDIO_DIR / file_name).is_file()
                and (AUDIO_DIR / file_name).suffix.lower() in AUDIO_EXTENSIONS
            ),
            key=str.casefold,
        )

        existing_data = _read_audio_info_unlocked()
        existing_map = {
            audio.get("fileName"): audio
            for audio in existing_data.get("audios", [])
            if audio.get("fileName")
        }
        now = datetime.now().isoformat()
        audios = []
        for file_name in audio_files:
            existing = existing_map.get(file_name, {})
            if uploaded and uploaded["fileName"] == file_name:
                existing = {**existing, **uploaded}
            audios.append(
                {
                    **existing,
                    "fileName": file_name,
                    "category": existing.get("category", ""),
                    "tags": existing.get("tags", []),
                    "author": existing["author"] if existing else extract_author(file_name),
                    "title": existing.get("title") or extract_title(file_name) or file_name,
                    "path": f"/api/audio/file/{file_name}",
                    "playCount": int(existing.get("playCount", 0)),
                    "listenDuration": int(existing.get("listenDuration", 0)),
                    "lastPlayed": existing.get("lastPlayed"),
                    "addedAt": existing.get("addedAt", now),
                }
            )

        result = {
            "success": True,
            "audios": audios,
            "categories": existing_data["categories"],
            "updatedAt": now,
            "totalAudios": len(audios),
            "totalAuthors": len({audio["author"] for audio in audios}),
        }
        if uploaded and uploaded["category"] and uploaded["category"] not in result["categories"]:
            result["categories"].append(uploaded["category"])
        write_json_file(AUDIO_INFO_FILE, result)
        return result


def update_play_info(
    file_name: str,
    play_count: int | None = None,
    listen_duration: int | None = None,
    last_played: str | None = None,
) -> dict:
    with path_lock(AUDIO_INFO_FILE):
        data = _read_audio_info_unlocked()
        audio = next(
            (item for item in data["audios"] if item.get("fileName") == file_name),
            None,
        )
        if not audio:
            raise KeyError(f"音频不存在: {file_name}")

        if play_count is not None:
            audio["playCount"] = max(0, play_count)
        if listen_duration is not None:
            audio["listenDuration"] = max(0, listen_duration)
        if last_played is not None:
            audio["lastPlayed"] = last_played

        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(AUDIO_INFO_FILE, data)
        return data


def _metadata(title: str, author: str, category: str, tags: list[str]) -> dict:
    return {
        "title": title.strip(),
        "author": author.strip() or "未知作者",
        "category": category.strip(),
        "tags": list(dict.fromkeys(tag.strip() for tag in tags if tag.strip())),
    }


def update_metadata(file_name: str, title: str, author: str, category: str, tags: list[str]) -> dict:
    metadata = _metadata(title, author, category, tags)
    if not title.strip():
        raise ValueError("标题不能为空")
    with path_lock(AUDIO_INFO_FILE):
        data = _read_audio_info_unlocked()
        audio = next((item for item in data["audios"] if item.get("fileName") == file_name), None)
        if audio is None:
            raise KeyError(file_name)
        audio.update(metadata)
        if audio["category"] and audio["category"] not in data["categories"]:
            data["categories"].append(audio["category"])
        data["totalAuthors"] = len({item["author"] for item in data["audios"]})
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(AUDIO_INFO_FILE, data)
    return metadata


def upload_audio(
    file_name: str, stream: BinaryIO, *, title: str = "", author: str = "",
    category: str = "", tags: list[str] | None = None,
) -> dict:
    name = file_name.strip()
    if not name or PureWindowsPath(name).is_reserved() or any(
        char in '<>:"/\\|?*' or ord(char) < 32 for char in name
    ):
        raise ValueError("无效的音频文件名")
    if Path(name).suffix.lower() not in AUDIO_EXTENSIONS:
        raise ValueError("不支持此音频扩展名")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    target = AUDIO_DIR / name
    with path_lock(AUDIO_INFO_FILE):
        # Exclusive creation protects existing files, including simultaneous uploads.
        output = target.open("xb")
        try:
            with output:
                if not copyfileobj_limited(stream, output, UPLOAD_MAX_FILE_SIZE):
                    raise ValueError("音频文件为空")
            metadata = _metadata(title.strip() or name, author.strip() or extract_author(name), category, tags or [])
            library = scan_and_update(uploaded={"fileName": name, **metadata})
        except Exception:
            target.unlink(missing_ok=True)
            raise
    return next(item for item in library["audios"] if item["fileName"] == name)


def change_category(action: str, name: str, new_name: str = "") -> dict:
    name = name.strip()
    target = new_name.strip() if action == "rename" else name
    if action not in {"create", "rename", "delete"} or not name or not target:
        raise ValueError("请填写分类名称")
    with path_lock(AUDIO_INFO_FILE):
        data = _read_audio_info_unlocked()
        categories = data["categories"]
        if action != "create" and name not in categories:
            raise KeyError(name)
        if action != "delete" and target in categories:
            raise ValueError("分类名称已存在")
        if action == "create":
            categories.append(target)
        else:
            if action == "delete":
                categories.remove(name)
                target = ""
            else:
                categories[categories.index(name)] = target
            for item in data["audios"]:
                if item["category"] == name:
                    item["category"] = target
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(AUDIO_INFO_FILE, data)
        return {"categories": categories}
