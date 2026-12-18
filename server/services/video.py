"""视频相关业务逻辑。"""

import hashlib
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from config import TAG_KEYWORDS, VIDEO_DIR, VIDEO_EXTENSIONS, VIDEO_INFO_FILE
from services.storage import (
    path_lock,
    read_json_file,
    safe_join,
    write_json_file,
)


# ========== 作者 / 标题提取 ==========


def is_tag(text: str) -> bool:
    """判断【】中的内容是否为标签而非作者名。"""
    return any(kw in text for kw in TAG_KEYWORDS)


def extract_author(file_name: str) -> str:
    """从文件名中提取作者。"""
    name = Path(file_name).stem

    # 规则1: 开头的【作者】
    m = re.match(r"^【(.+?)】", name)
    if m:
        return m.group(1)

    # 规则2: 非开头的【作者】（排除标签）
    for m in re.finditer(r"【(.+?)】", name):
        if not is_tag(m.group(1)):
            return m.group(1)

    # 规则3: 以 "-" 或 "~" 分隔，取最先出现的分隔符之前的部分
    positions = []
    dash_pos = name.find("-")
    tilde_pos = name.find("~")
    if dash_pos >= 0:
        positions.append(dash_pos)
    if tilde_pos >= 0:
        positions.append(tilde_pos)
    if positions:
        author = name[: min(positions)].strip()
        if author:
            return author

    return "未知"


def extract_title(file_name: str) -> str:
    """从文件名中提取标题（去掉作者前缀和扩展名）。"""
    name = Path(file_name).stem
    author = extract_author(file_name)

    # 去掉开头的【作者】
    title = re.sub(r"^【.+?】\s*", "", name)

    # 去掉 "作者-" 或 "作者~" 前缀
    if title.startswith(author):
        title = title[len(author) :]
        if title.startswith("-") or title.startswith("~"):
            title = title[1:]

    return title.strip() or name


DETAIL_LIMITS = {"title": 120, "author": 80, "dance": 80}
CAST_VALUES = {"single": "单人", "group": "多人"}


def _clean_detail(value, limit: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) > limit:
        raise ValueError("填写内容过长")
    return text


def _clean_cast(value) -> str:
    cast = str(value or "").strip()
    if cast and cast not in CAST_VALUES:
        raise ValueError("人数只能是单人或多人")
    return cast


def catalog_fields(file_name: str, fields: dict | None) -> dict:
    """User-entered title, author, dance, and cast. Blank values stay absent."""
    source = fields or {}
    extra: dict = {}
    for key, limit in DETAIL_LIMITS.items():
        text = _clean_detail(source.get(key), limit)
        if not text:
            continue
        if key == "title" and text == extract_title(file_name):
            continue
        if key == "author" and text == extract_author(file_name):
            continue
        extra[key] = text
        if key in {"title", "author"}:
            extra[f"{key}Locked"] = True
    cast = _clean_cast(source.get("cast"))
    if cast:
        extra["cast"] = cast
    return extra


# ========== 视频信息读写 ==========


def _empty_video_info() -> dict:
    return {"videos": [], "updatedAt": None}


def _read_video_info_unlocked() -> dict:
    if not VIDEO_INFO_FILE.exists():
        return _empty_video_info()
    data = read_json_file(VIDEO_INFO_FILE, None)
    if not isinstance(data, dict) or not isinstance(data.get("videos", []), list):
        raise OSError("视频资料读取失败，已停止写入")
    data.setdefault("videos", [])
    return data


def read_video_info() -> dict:
    with path_lock(VIDEO_INFO_FILE):
        return _read_video_info_unlocked()


def write_video_info(data: dict):
    with path_lock(VIDEO_INFO_FILE):
        write_json_file(VIDEO_INFO_FILE, data)


# ========== 扫描与更新 ==========


def list_local_video_names() -> list[str]:
    """Top-level video files only. Callers that publish videos.json must hold path_lock."""
    try:
        entries = list(VIDEO_DIR.iterdir())
    except OSError as exc:
        raise OSError(f"读取视频目录失败: {exc}") from exc
    return sorted(
        (
            path.name
            for path in entries
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
        ),
        key=str.casefold,
    )


def _summarize_videos(videos: list[dict]) -> dict:
    authors = {item.get("author") for item in videos}
    orientation_counts = {"landscape": 0, "portrait": 0, "square": 0, "unknown": 0}
    for video in videos:
        orientation = video.get("orientation", "unknown")
        orientation_counts[orientation if orientation in orientation_counts else "unknown"] += 1
    return {
        "totalVideos": len(videos),
        "totalAuthors": len(authors),
        "orientationCounts": orientation_counts,
        "metadataErrors": sum(item.get("probeStatus") == "error" for item in videos),
    }


def scan_and_update() -> dict:
    """扫描视频目录并更新 videos.json，保留已有的播放数据。"""
    if not VIDEO_DIR.exists():
        raise FileNotFoundError(f"视频目录不存在: {VIDEO_DIR}")

    with path_lock(VIDEO_INFO_FILE):
        video_files = list_local_video_names()
        existing_data = _read_video_info_unlocked()
        existing_map = {v["fileName"]: v for v in existing_data.get("videos", [])}
        network_videos = [
            video
            for video in existing_data.get("videos", [])
            if video.get("sourceType") == "network" and video.get("url")
        ]

        now = datetime.now().isoformat()
        videos = []
        for file_name in video_files:
            existing = existing_map.get(file_name) or {}
            item = {
                **existing,
                "fileName": file_name,
                "path": f"/api/video/file/{file_name}",
                "playCount": existing["playCount"] if existing else 0,
                "watchDuration": existing["watchDuration"] if existing else 0,
                "lastPlayed": existing["lastPlayed"] if existing else None,
                "addedAt": existing["addedAt"] if existing else now,
            }
            if not item.get("titleLocked"):
                item["title"] = extract_title(file_name)
            if not item.get("authorLocked"):
                item["author"] = extract_author(file_name)
            videos.append(item)

        videos.extend(network_videos)
        result = {
            **existing_data,
            "success": True,
            "videos": videos,
            "updatedAt": now,
            **_summarize_videos(videos),
        }
        write_json_file(VIDEO_INFO_FILE, result)
        return result


def upsert_local_video(file_name: str, metadata: dict) -> dict:
    """Insert or refresh one local video after the file is already in VIDEO_DIR."""
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        videos = list(data.get("videos") or [])
        existing = next(
            (
                item
                for item in videos
                if item.get("fileName") == file_name and item.get("sourceType") != "network"
            ),
            None,
        )
        now = datetime.now().isoformat()
        item = {
            **(existing or {}),
            "fileName": file_name,
            "author": extract_author(file_name),
            "title": extract_title(file_name),
            "path": f"/api/video/file/{file_name}",
            "playCount": existing.get("playCount", 0) if existing else 0,
            "watchDuration": existing.get("watchDuration", 0) if existing else 0,
            "lastPlayed": existing.get("lastPlayed") if existing else None,
            "addedAt": existing.get("addedAt", now) if existing else now,
            **metadata,
        }
        if existing:
            videos[videos.index(existing)] = item
        else:
            videos.append(item)
        result = {
            **data,
            "videos": videos,
            "updatedAt": now,
            **_summarize_videos(videos),
        }
        write_json_file(VIDEO_INFO_FILE, result)
        return item


def viewing_state(data):
    favorites = []
    progress = {}
    for item in data["videos"]:
        if item.get("favorite"):
            favorites.append(item["fileName"])
        if item.get("resume"):
            progress[item["fileName"]] = item["resume"]
    state = {"favorites": favorites, "progress": progress}
    state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    return state


def update_viewing(change):
    # Update only the submitted fields so another device's favorite survives a seek.
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        item = next((v for v in data["videos"] if v["fileName"] == change.fileName), None)
        if item is None:
            raise KeyError(change.fileName)
        if change.favorite is not None:
            item["favorite"] = change.favorite
        if change.resume is not None:
            item["resume"] = change.resume.model_dump()
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(VIDEO_INFO_FILE, data)


def import_viewing(legacy):
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        favorites = set(legacy.favorites)
        for item in data["videos"]:
            name = item["fileName"]
            if name in favorites:
                item.setdefault("favorite", True)
            if name in legacy.progress:
                item.setdefault("resume", legacy.progress[name].model_dump())
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(VIDEO_INFO_FILE, data)
        return viewing_state(data)


class CategoryConflict(Exception):
    pass


def category_state(data: dict) -> dict:
    state = {
        "categories": data.get("categories", []),
        "files": [[v["fileName"], v["categoryId"]] for v in data["videos"] if v.get("categoryId")],
    }
    state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    return state


def _check_revision(data, revision):
    if category_state(data)["revision"] != revision:
        raise CategoryConflict("分类已在其他设备更新，请核对后重试")


def _category_name(value):
    name = value.strip()
    if not name or len(name) > 24:
        raise ValueError("分类名称应为 1 到 24 个字符")
    return name


def change_categories(change):
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        _check_revision(data, change.revision)
        categories = data.setdefault("categories", [])
        by_name = {c["name"].casefold(): c for c in categories}
        videos = {v["fileName"]: v for v in data["videos"]}
        target = next((c for c in categories if c["id"] == change.id), None)

        def create(name):
            item = {"id": uuid.uuid4().hex, "name": name}
            categories.append(item)
            by_name[name.casefold()] = item
            return item

        if change.action == "import":
            ids = {}
            for old in change.categories:
                name = _category_name(old.name)
                ids[old.id] = (by_name.get(name.casefold()) or create(name))["id"]
            for file, old_id in change.assignments:
                if file in videos and old_id in ids and not videos[file].get("categoryId"):
                    videos[file]["categoryId"] = ids[old_id]
        elif change.action in ("create", "rename"):
            name = _category_name(change.name)
            if change.action == "rename" and not target:
                raise ValueError("分类不存在")
            if name.casefold() in by_name and (change.action == "create" or by_name[name.casefold()] != target):
                raise ValueError("已有同名分类")
            if change.action == "create":
                target = create(name)
            else:
                target["name"] = name
        elif change.action == "delete":
            if not target:
                raise ValueError("分类不存在")
            categories.remove(target)
            for video in videos.values():
                if video.get("categoryId") == change.id:
                    video.pop("categoryId")
        elif change.action == "assign":
            if not target and change.id != "none":
                raise ValueError("分类不存在")
            if not change.files or not videos.keys() >= set(change.files):
                raise ValueError("视频列表已变化，请刷新后重试")
            for file in change.files:
                if target:
                    videos[file]["categoryId"] = change.id
                else:
                    videos[file].pop("categoryId", None)
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(VIDEO_INFO_FILE, data)
        return {**category_state(data), "id": target["id"] if target else None}


def update_video_details(file_name: str, fields: dict | None) -> dict:
    """Replace title, author, dance, and cast. The file name and play stats stay."""
    source = fields or {}
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        video = next((item for item in data["videos"] if item.get("fileName") == file_name), None)
        if not video:
            raise KeyError(f"视频不存在: {file_name}")
        category_id = source.get("categoryId")
        if category_id is not None:
            _check_revision(data, source.get("categoryRevision"))
            if category_id == "none":
                video.pop("categoryId", None)
            elif any(c["id"] == category_id for c in data.get("categories", [])):
                video["categoryId"] = category_id
            else:
                raise ValueError("分类不存在")
        if video.get("sourceType") == "network":
            _apply_network_details(video, source)
        else:
            _apply_local_details(video, file_name, source)
        data["updatedAt"] = datetime.now().isoformat()
        data.update(_summarize_videos(data["videos"]))
        write_json_file(VIDEO_INFO_FILE, data)
        return video


def _apply_local_details(video: dict, file_name: str, fields: dict) -> None:
    details = catalog_fields(file_name, fields)
    for key in ("title", "titleLocked", "author", "authorLocked", "dance", "cast"):
        video.pop(key, None)
    video["title"] = details.get("title", extract_title(file_name))
    video["author"] = details.get("author", extract_author(file_name))
    if details.get("titleLocked"):
        video["titleLocked"] = True
    if details.get("authorLocked"):
        video["authorLocked"] = True
    if "dance" in details:
        video["dance"] = details["dance"]
    if "cast" in details:
        video["cast"] = details["cast"]


def _apply_network_details(video: dict, fields: dict) -> None:
    title = _clean_detail(fields.get("title"), DETAIL_LIMITS["title"])
    author = _clean_detail(fields.get("author"), DETAIL_LIMITS["author"])
    dance = _clean_detail(fields.get("dance"), DETAIL_LIMITS["dance"])
    cast = _clean_cast(fields.get("cast"))
    if title:
        video["title"] = title
    elif not str(video.get("title") or "").strip():
        video["title"] = "网络视频"
    video["author"] = author
    if dance:
        video["dance"] = dance
    else:
        video.pop("dance", None)
    if cast:
        video["cast"] = cast
    else:
        video.pop("cast", None)
    video.pop("titleLocked", None)
    video.pop("authorLocked", None)


def update_play_info(
    file_name: str,
    play_count=None,
    watch_duration=None,
    last_played=None,
    **metadata,
) -> dict:
    """更新单个视频的播放信息，返回更新后的数据字典。"""
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        video = next((v for v in data["videos"] if v["fileName"] == file_name), None)
        if not video:
            raise KeyError(f"视频不存在: {file_name}")

        if play_count is not None:
            video["playCount"] = play_count
        if watch_duration is not None:
            video["watchDuration"] = watch_duration
        if last_played is not None:
            video["lastPlayed"] = last_played
        for key in (
            "width",
            "height",
            "displayWidth",
            "displayHeight",
            "duration",
            "aspectRatio",
            "orientation",
            "orientationLabel",
        ):
            if metadata.get(key) is not None:
                video[key] = metadata[key]

        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(VIDEO_INFO_FILE, data)
        return data


def add_network_video(url: str, title: str | None = None, author: str | None = None) -> dict:
    """保存一个浏览器可直接播放的网络视频地址。"""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("请输入有效的 HTTP 或 HTTPS 视频地址")
    normalized_url = parsed.geturl()

    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        duplicate = next(
            (
                item
                for item in data["videos"]
                if item.get("sourceType") == "network" and item.get("url") == normalized_url
            ),
            None,
        )
        if duplicate:
            raise KeyError("这个网络视频已经在媒体库中")

        path_name = unquote(Path(parsed.path).name)
        inferred_title = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", path_name).strip() or "网络视频"
        now = datetime.now().isoformat()
        item = {
            "fileName": f"network:{uuid.uuid4().hex}",
            "sourceType": "network",
            "url": normalized_url,
            "path": normalized_url,
            "title": (title or "").strip() or inferred_title,
            "author": (author or "").strip() or "网络来源",
            "playCount": 0,
            "watchDuration": 0,
            "lastPlayed": None,
            "addedAt": now,
            "orientation": "unknown",
            "orientationLabel": "待识别",
        }
        data["videos"].append(item)
        data["updatedAt"] = now
        write_json_file(VIDEO_INFO_FILE, data)
        return item


def delete_local_video(file_name: str) -> None:
    """Remove one catalogued local file. Network rows and paths outside the library stay."""
    normalized = str(file_name or "").replace("\\", "/").lstrip("/")
    if not normalized or normalized.split("/", 1)[0] == ".uploads":
        raise KeyError("视频不存在")
    if Path(normalized).suffix.lower() not in VIDEO_EXTENSIONS:
        raise KeyError("视频不存在")
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        item = next(
            (
                video
                for video in data["videos"]
                if video.get("fileName") == file_name and video.get("sourceType") != "network"
            ),
            None,
        )
        if not item:
            raise KeyError("视频不存在")
        try:
            path = safe_join(VIDEO_DIR, file_name)
        except ValueError as exc:
            raise KeyError("视频不存在") from exc
        if path.is_dir():
            raise KeyError("视频不存在")
        try:
            if path.exists() or path.is_symlink():
                path.unlink()
        except OSError as exc:
            raise OSError("文件删除失败") from exc
        data["videos"] = [video for video in data["videos"] if video is not item]
        data["updatedAt"] = datetime.now().isoformat()
        data.update(_summarize_videos(data["videos"]))
        write_json_file(VIDEO_INFO_FILE, data)


def delete_network_video(file_name: str) -> None:
    with path_lock(VIDEO_INFO_FILE):
        data = _read_video_info_unlocked()
        item = next(
            (video for video in data["videos"] if video.get("fileName") == file_name),
            None,
        )
        if not item or item.get("sourceType") != "network":
            raise KeyError("网络视频不存在")
        data["videos"] = [video for video in data["videos"] if video is not item]
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(VIDEO_INFO_FILE, data)
