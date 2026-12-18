"""书签数据与缩略图相关业务逻辑。"""

import logging
from time import perf_counter
from threading import Event, Thread
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import BOOKMARK_IMAGES_DIR, BOOKMARKS_FILE, IMAGE_EXTENSIONS
from services.storage import (
    IMAGE_MAX_FILE_SIZE,
    atomic_write_bytes,
    path_lock,
    read_json_file,
    safe_join,
    validate_id,
    write_json_file,
)
from services.prompt_thumbnails import generate_thumbnail


def bookmark_thumbnail_path(bookmark_id: str) -> Optional[Path]:
    source = bookmark_image_path(bookmark_id)
    if source is None:
        return None
    target = safe_join(BOOKMARK_IMAGES_DIR, "thumbnails", f"{source.stem}.webp")
    with path_lock(target):
        generate_thumbnail(source, target, cover=False)
    return target if target.is_file() else source


def _empty_bookmark_state() -> dict:
    return {
        "version": 1,
        "updatedAt": None,
        "folders": [],
        "bookmarks": [],
        "tags": [],
        "lastView": "__all__",
        "visits": {},
    }


class BookmarkConflict(Exception):
    pass


def _stored_state():
    if not BOOKMARKS_FILE.exists():
        return _empty_bookmark_state()
    data = read_json_file(BOOKMARKS_FILE, None)
    if not isinstance(data, dict) or not isinstance(data.get("visits", {}), dict) or any(
        not isinstance(data.get(key, []), list) for key in ("folders", "bookmarks", "tags")
    ):
        raise OSError("链接库读取失败，已停止写入")
    return {**_empty_bookmark_state(), **data}


def file_revision():
    try:
        stamp = BOOKMARKS_FILE.stat()
        return f"{stamp.st_mtime_ns}-{stamp.st_size}"
    except FileNotFoundError:
        return "empty"


def read_bookmark_state(revision=None) -> dict:
    with path_lock(BOOKMARKS_FILE):
        current = file_revision()
        if revision == current:
            return {"revision": current}
        result = _stored_state()
        result["revision"] = current
        # Read versions from files so stale client saves cannot restore an old version.
        versions = {}
        if BOOKMARK_IMAGES_DIR.exists():
            for image in BOOKMARK_IMAGES_DIR.iterdir():
                if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS:
                    versions[image.stem] = str(image.stat().st_mtime_ns)
        result["bookmarks"] = [
            {**item, "imageVersion": versions.get(str(item.get("id")), "")}
            for item in result["bookmarks"]
        ]
        return result


def write_bookmark_state(state: dict) -> dict:
    with path_lock(BOOKMARKS_FILE):
        existing = _stored_state()
        if state.get("baseVersion") is not None and state["baseVersion"] != (existing["updatedAt"] or ""):
            raise BookmarkConflict("链接库已在其他设备更新")
        ids = {item.get("id") for item in state.get("bookmarks", [])}
        result = {
            **existing,
            "version": 1,
            "updatedAt": datetime.now().isoformat(),
            "folders": state.get("folders", []),
            "bookmarks": state.get("bookmarks", []),
            "tags": state.get("tags", []),
            "lastView": state.get("lastView") or existing["lastView"],
            "visits": {key: value for key, value in existing["visits"].items() if key in ids},
            "quickLinksMigrated": bool(existing.get("quickLinksMigrated") or state.get("quickLinksMigrated")),
        }
        write_json_file(BOOKMARKS_FILE, result)
        return result


def update_activity(action: str, key: str) -> dict:
    with path_lock(BOOKMARKS_FILE):
        state = _stored_state()
        if action == "visit":
            if not any(item.get("id") == key for item in state["bookmarks"]):
                raise KeyError("链接不存在")
            state["visits"][key] = datetime.now(timezone.utc).isoformat()
        elif action == "clear":
            state["visits"] = {}
        elif action == "view":
            if key not in {"__all__", "__recent__", "__favorites__", "__history__"} and not any(
                folder.get("id") == key for folder in state["folders"]
            ):
                raise KeyError("目录不存在")
            state["lastView"] = key
        else:
            raise ValueError("未知操作")
        write_json_file(BOOKMARKS_FILE, state)
        return {"visits": state["visits"], "lastView": state["lastView"]}


def bookmark_image_path(bookmark_id: str) -> Optional[Path]:
    """查找书签对应的缩略图文件（任意扩展名）。"""
    bookmark_id = validate_id(bookmark_id, "书签 ID")
    if not BOOKMARK_IMAGES_DIR.exists():
        return None
    for suffix in sorted(IMAGE_EXTENSIONS):
        candidate = safe_join(BOOKMARK_IMAGES_DIR, f"{bookmark_id}{suffix}")
        if candidate.is_file():
            return candidate
    return None


def upload_bookmark_image(bookmark_id: str, suffix: str, content: bytes) -> str:
    """为书签上传缩略图（覆盖已有图片），返回文件名。"""
    bookmark_id = validate_id(bookmark_id, "书签 ID")
    with path_lock(safe_join(BOOKMARK_IMAGES_DIR, "thumbnails", f"{bookmark_id}.webp")):
        suffix = suffix.lower()
        if suffix not in IMAGE_EXTENSIONS:
            raise ValueError(f"不支持的图片格式: {suffix}")
        if len(content) > IMAGE_MAX_FILE_SIZE:
            raise ValueError(f"文件过大，上限 {IMAGE_MAX_FILE_SIZE // (1024 * 1024)}MB")
    
        BOOKMARK_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        existing = bookmark_image_path(bookmark_id)
        if existing and existing.exists():
            existing.unlink()
    
        target = safe_join(BOOKMARK_IMAGES_DIR, f"{bookmark_id}{suffix}")
        atomic_write_bytes(target, content)
        thumbnail = safe_join(BOOKMARK_IMAGES_DIR, "thumbnails", f"{bookmark_id}.webp")
        thumbnail.unlink(missing_ok=True)
        bookmark_thumbnail_path(bookmark_id)
        return target.name


def delete_bookmark_image(bookmark_id: str):
    """删除书签缩略图。不存在时不报错。"""
    bookmark_id = validate_id(bookmark_id, "书签 ID")
    with path_lock(safe_join(BOOKMARK_IMAGES_DIR, "thumbnails", f"{bookmark_id}.webp")):
        img = bookmark_image_path(bookmark_id)
        if img and img.exists():
            img.unlink()
        safe_join(BOOKMARK_IMAGES_DIR, "thumbnails", f"{bookmark_id}.webp").unlink(missing_ok=True)


_warmup_stop = Event()
_warmup_thread = None


def start_thumbnail_warmup():
    """Process legacy files sequentially off the request/event-loop thread."""
    global _warmup_thread
    if _warmup_thread and _warmup_thread.is_alive():
        return
    _warmup_stop.clear()

    def warmup():
        started = perf_counter()
        try:
            scan_images()
        finally:
            print(f"[startup] background thumbnail scan: {(perf_counter()-started)*1000:.1f} ms", flush=True)

    def scan_images():
        if not BOOKMARK_IMAGES_DIR.exists():
            return
        for source in BOOKMARK_IMAGES_DIR.iterdir():
            if _warmup_stop.is_set():
                break
            if source.is_file() and source.suffix.lower() in IMAGE_EXTENSIONS:
                try:
                    bookmark_thumbnail_path(source.stem)
                except (OSError, ValueError):
                    logging.getLogger(__name__).exception("Bookmark thumbnail warmup failed: %s", source.name)

    _warmup_thread = Thread(target=warmup, name="bookmark-thumbnails", daemon=True)
    _warmup_thread.start()


def stop_thumbnail_warmup():
    _warmup_stop.set()
