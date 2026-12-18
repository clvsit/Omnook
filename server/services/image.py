"""图片库：目录与图片的增删改查。"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from PIL import Image, ImageOps
from services.prompt_thumbnails import _atomic_save_webp, _prepare_mode
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from config import IMAGE_DIR, IMAGE_EXTENSIONS, IMAGE_INFO_FILE
from services.storage import (
    IMAGE_MAX_FILE_SIZE,
    atomic_write_bytes,
    path_lock,
    read_json_file,
    safe_join,
    validate_id,
    write_json_file,
)

UNCATEGORIZED_NAME = "未分类"


def new_id() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S%f") + os.urandom(3).hex()


def _empty_data() -> dict:
    return {"folders": [], "images": [], "updatedAt": None}


def _normalize_library(data: dict) -> dict:
    data.setdefault("folders", [])
    data.setdefault("images", [])
    for folder in data["folders"]:
        parent_id = folder.get("parentId") or None
        folder["parentId"] = parent_id
    for key in list(data.keys()):
        if key not in {"folders", "images", "updatedAt"}:
            data.pop(key, None)
    return data


def _prune_missing_files(data: dict) -> bool:
    kept = []
    changed = False
    for item in data["images"]:
        folder_id = item.get("folderId")
        file_name = item.get("fileName")
        if not item.get("id") or not folder_id or not file_name:
            changed = True
            continue
        path = IMAGE_DIR / folder_id / file_name
        if path.exists() and path.is_file():
            kept.append(item)
        else:
            changed = True
    if changed:
        data["images"] = kept
    return changed


def _public_image(item: dict) -> dict:
    image_id = item["id"]
    return {
        "id": image_id,
        "folderId": item.get("folderId"),
        "title": item.get("title") or "",
        "description": item.get("description") or "",
        "originalName": item.get("originalName") or item.get("fileName") or "",
        "fileName": item.get("fileName") or "",
        "fileSize": int(item.get("fileSize") or 0),
        "path": f"/api/image/{image_id}/file",
        "imageVersion": _file_version(_image_path(item)),
        "createdAt": item.get("createdAt"),
        "updatedAt": item.get("updatedAt"),
    }


def _load_unlocked() -> dict:
    data = read_json_file(IMAGE_INFO_FILE, None) if IMAGE_INFO_FILE.exists() else _empty_data()
    if not isinstance(data, dict):
        raise OSError("无法读取图片库，已停止写入")
    data = _normalize_library(data)
    _migrate_legacy_unlocked(data)
    if _prune_missing_files(data):
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(IMAGE_INFO_FILE, data)
    return data


@contextmanager
def _images_rw():
    with path_lock(IMAGE_INFO_FILE):
        data = _load_unlocked()
        yield data
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(IMAGE_INFO_FILE, data)


_library_cache = None
_library_cache_key = None
_library_cache_at = 0
_image_index = {}


def _file_version(path: Path) -> str:
    try:
        stat = path.stat()
        return f"{stat.st_mtime_ns}-{stat.st_size}"
    except OSError:
        return ""


def read_library() -> dict:
    global _library_cache, _library_cache_key, _library_cache_at, _image_index
    with path_lock(IMAGE_INFO_FILE):
        key = (str(IMAGE_DIR.resolve()), str(IMAGE_INFO_FILE.resolve()), _file_version(IMAGE_INFO_FILE))
        if key != _library_cache_key or time.monotonic() - _library_cache_at > 5:
            _library_cache = _load_unlocked()
            _image_index = {item["id"]: item for item in _library_cache["images"]}
            _library_cache_key = (key[0], key[1], _file_version(IMAGE_INFO_FILE))
            _library_cache_at = time.monotonic()
        return _library_cache


def _folder_dir(folder_id: str) -> Path:
    folder_id = validate_id(folder_id, "目录 ID")
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    return safe_join(IMAGE_DIR, folder_id)


def _image_path(item: dict) -> Path:
    return safe_join(_folder_dir(item["folderId"]), item["fileName"])


def _ensure_uncategorized(data: dict) -> dict:
    existing = next((folder for folder in data["folders"] if folder.get("name") == UNCATEGORIZED_NAME), None)
    if existing:
        return existing
    folder = {
        "id": new_id(),
        "name": UNCATEGORIZED_NAME,
        "parentId": None,
        "createdAt": datetime.now().isoformat(),
    }
    data["folders"].append(folder)
    return folder


def _move_file_into_folder(src: Path, folder_id: str, image_id: str) -> tuple[str, int]:
    suffix = src.suffix.lower()
    if suffix not in IMAGE_EXTENSIONS:
        raise ValueError("不支持的图片格式")
    folder_dir = _folder_dir(folder_id)
    folder_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"{image_id}{suffix}"
    target = safe_join(folder_dir, file_name)
    if src.resolve() != target.resolve():
        shutil.move(str(src), str(target))
    size = target.stat().st_size if target.exists() else 0
    return file_name, size


def _migrate_legacy_unlocked(data: dict) -> None:
    """把旧版扁平图库和目录根下的散落文件收进「未分类」。"""
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    changed = False
    loose_files = [
        path
        for path in IMAGE_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    ]
    legacy_items = [
        item
        for item in data["images"]
        if isinstance(item, dict) and not item.get("id")
    ]
    if not loose_files and not legacy_items:
        return

    folder = _ensure_uncategorized(data)
    known_names = {item.get("fileName") for item in data["images"] if item.get("fileName")}

    for item in list(data["images"]):
        if item.get("id") and item.get("folderId"):
            continue
        file_name = item.get("fileName")
        if not file_name:
            data["images"].remove(item)
            changed = True
            continue
        src = IMAGE_DIR / file_name
        if not src.exists() or not src.is_file():
            data["images"].remove(item)
            changed = True
            continue
        image_id = new_id()
        title = (item.get("title") or Path(file_name).stem).strip()
        created_at = item.get("addedAt") or item.get("createdAt") or datetime.now().isoformat()
        stored_name, size = _move_file_into_folder(src, folder["id"], image_id)
        item.clear()
        item.update(
            {
                "id": image_id,
                "folderId": folder["id"],
                "title": title,
                "description": "",
                "originalName": file_name,
                "fileName": stored_name,
                "fileSize": size,
                "createdAt": created_at,
                "updatedAt": datetime.now().isoformat(),
            }
        )
        changed = True

    for src in loose_files:
        if not src.exists() or src.name in known_names:
            continue
        image_id = new_id()
        stored_name, size = _move_file_into_folder(src, folder["id"], image_id)
        data["images"].append(
            {
                "id": image_id,
                "folderId": folder["id"],
                "title": src.stem,
                "description": "",
                "originalName": src.name,
                "fileName": stored_name,
                "fileSize": size,
                "createdAt": datetime.now().isoformat(),
                "updatedAt": datetime.now().isoformat(),
            }
        )
        changed = True

    if changed:
        data["updatedAt"] = datetime.now().isoformat()
        write_json_file(IMAGE_INFO_FILE, data)


def _parent_id(folder: dict) -> str | None:
    return folder.get("parentId") or None


def _children_map(folders: list[dict]) -> dict[str | None, list[str]]:
    mapping: dict[str | None, list[str]] = {}
    for folder in folders:
        mapping.setdefault(_parent_id(folder), []).append(folder["id"])
    return mapping


def _descendant_ids(folders: list[dict], folder_id: str) -> list[str]:
    mapping = _children_map(folders)
    result: list[str] = []
    stack = list(mapping.get(folder_id, []))
    while stack:
        current = stack.pop()
        result.append(current)
        stack.extend(mapping.get(current, []))
    return result


def _resolve_parent_id(data: dict, parent_id: str | None) -> str | None:
    if not parent_id:
        return None
    parent_id = validate_id(parent_id, "目录 ID")
    if not any(folder["id"] == parent_id for folder in data["folders"]):
        raise KeyError("上级目录不存在")
    return parent_id


def _name_taken(data: dict, name: str, parent_id: str | None, exclude_id: str | None = None) -> bool:
    parent_id = parent_id or None
    for folder in data["folders"]:
        if exclude_id and folder["id"] == exclude_id:
            continue
        if _parent_id(folder) == parent_id and folder["name"] == name:
            return True
    return False


def _public_folder(folder: dict, image_count: int, total_image_count: int, child_count: int) -> dict:
    return {
        "id": folder["id"],
        "name": folder["name"],
        "parentId": _parent_id(folder),
        "createdAt": folder.get("createdAt"),
        "imageCount": image_count,
        "totalImageCount": total_image_count,
        "childCount": child_count,
    }


def _decorate_folders(data: dict) -> list[dict]:
    direct_counts: dict[str, int] = {}
    for image in data["images"]:
        folder_id = image.get("folderId")
        if folder_id:
            direct_counts[folder_id] = direct_counts.get(folder_id, 0) + 1
    children = _children_map(data["folders"])
    decorated = []
    for folder in data["folders"]:
        tree_ids = [folder["id"], *_descendant_ids(data["folders"], folder["id"])]
        total = sum(direct_counts.get(item_id, 0) for item_id in tree_ids)
        decorated.append(
            _public_folder(
                folder,
                direct_counts.get(folder["id"], 0),
                total,
                len(children.get(folder["id"], [])),
            )
        )
    decorated.sort(key=lambda item: ((item.get("parentId") or ""), item.get("createdAt") or "", item["name"]))
    return decorated


def list_folders() -> list[dict]:
    return _decorate_folders(read_library())


def create_folder(name: str, parent_id: str | None = None) -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("目录名称不能为空")
    with _images_rw() as data:
        parent_id = _resolve_parent_id(data, parent_id)
        if _name_taken(data, name, parent_id):
            raise ValueError(f"同一级已有目录「{name}」")
        folder = {
            "id": new_id(),
            "name": name,
            "parentId": parent_id,
            "createdAt": datetime.now().isoformat(),
        }
        data["folders"].append(folder)
        _folder_dir(folder["id"]).mkdir(parents=True, exist_ok=True)
        return _public_folder(folder, 0, 0, 0)


def update_folder(folder_id: str, name: str | None = None, parent_id: str | None = None, move_parent: bool = False) -> dict:
    folder_id = validate_id(folder_id, "目录 ID")
    with _images_rw() as data:
        folder = next((item for item in data["folders"] if item["id"] == folder_id), None)
        if not folder:
            raise KeyError("目录不存在")
        next_name = folder["name"] if name is None else name.strip()
        if not next_name:
            raise ValueError("目录名称不能为空")
        next_parent = _parent_id(folder)
        if move_parent:
            next_parent = _resolve_parent_id(data, parent_id)
            if next_parent == folder_id:
                raise ValueError("不能把目录移动到自己下面")
            if next_parent and next_parent in {folder_id, *_descendant_ids(data["folders"], folder_id)}:
                raise ValueError("不能把目录移动到自己的子目录下")
        if _name_taken(data, next_name, next_parent, exclude_id=folder_id):
            raise ValueError(f"同一级已有目录「{next_name}」")
        folder["name"] = next_name
        folder["parentId"] = next_parent
        decorated = next(item for item in _decorate_folders(data) if item["id"] == folder_id)
        return decorated


def delete_folder(folder_id: str) -> None:
    folder_id = validate_id(folder_id, "目录 ID")
    with _images_rw() as data:
        if not any(folder["id"] == folder_id for folder in data["folders"]):
            raise KeyError("目录不存在")
        remove_ids = {folder_id, *_descendant_ids(data["folders"], folder_id)}
        data["folders"] = [folder for folder in data["folders"] if folder["id"] not in remove_ids]
        for image in data["images"]:
            if image.get("folderId") in remove_ids:
                shutil.rmtree(IMAGE_DIR.parent / "image-derivatives" / image["id"], ignore_errors=True)
        data["images"] = [image for image in data["images"] if image.get("folderId") not in remove_ids]
    for item_id in remove_ids:
        folder_dir = IMAGE_DIR / item_id
        if folder_dir.exists():
            shutil.rmtree(folder_dir, ignore_errors=True)


def list_images(folder_id: str | None = None) -> list[dict]:
    data = read_library()
    items = data["images"]
    if folder_id:
        folder_id = validate_id(folder_id, "目录 ID")
        items = [item for item in items if item.get("folderId") == folder_id]
    items = sorted(items, key=lambda item: item.get("createdAt") or "", reverse=True)
    return [_public_image(item) for item in items]


def describe_images(image_ids: set[str]) -> dict[str, dict]:
    if not image_ids:
        return {}
    return {
        item["id"]: _public_image(item)
        for item in read_library()["images"]
        if item["id"] in image_ids
    }


def get_image(image_id: str) -> dict:
    image_id = validate_id(image_id, "图片 ID")
    data = read_library()
    item = _image_index.get(image_id)
    if not item:
        raise KeyError("图片不存在")
    return item


def image_file_path(image_id: str) -> Path:
    item = get_image(image_id)
    path = _image_path(item)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError("图片文件不存在")
    return path


def upload_images(folder_id: str, files: list[tuple[str, str, bytes]]) -> list[dict]:
    folder_id = validate_id(folder_id, "目录 ID")
    if not files:
        raise ValueError("请选择要上传的图片")
    uploaded = []
    with _images_rw() as data:
        folder = next((item for item in data["folders"] if item["id"] == folder_id), None)
        if not folder:
            raise KeyError("目录不存在")
        folder_dir = _folder_dir(folder_id)
        folder_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now().isoformat()
        for original_name, suffix, content in files:
            suffix = (suffix or "").lower()
            if suffix not in IMAGE_EXTENSIONS:
                raise ValueError(f"{original_name or '未命名'}: 不支持的图片格式")
            if len(content) > IMAGE_MAX_FILE_SIZE:
                raise ValueError(f"文件过大，上限 {IMAGE_MAX_FILE_SIZE // (1024 * 1024)}MB")
            image_id = new_id()
            file_name = f"{image_id}{suffix}"
            target = safe_join(folder_dir, file_name)
            atomic_write_bytes(target, content)
            title = Path(original_name or "image").stem.strip() or "未命名图片"
            item = {
                "id": image_id,
                "folderId": folder_id,
                "title": title,
                "description": "",
                "originalName": original_name or file_name,
                "fileName": file_name,
                "fileSize": len(content),
                "createdAt": now,
                "updatedAt": now,
            }
            data["images"].append(item)
            uploaded.append(_public_image(item))
    return uploaded


def update_image(image_id: str, title: str | None = None, description: str | None = None, folder_id: str | None = None) -> dict:
    image_id = validate_id(image_id, "图片 ID")
    with _images_rw() as data:
        item = next((image for image in data["images"] if image.get("id") == image_id), None)
        if not item:
            raise KeyError("图片不存在")
        if title is not None:
            cleaned = title.strip()
            if not cleaned:
                raise ValueError("图片标题不能为空")
            item["title"] = cleaned
        if description is not None:
            item["description"] = description.strip()
        if folder_id is not None:
            folder_id = validate_id(folder_id, "目录 ID")
            if folder_id != item.get("folderId"):
                folder = next((entry for entry in data["folders"] if entry["id"] == folder_id), None)
                if not folder:
                    raise KeyError("目标目录不存在")
                src = _image_path(item)
                dest_dir = _folder_dir(folder_id)
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = safe_join(dest_dir, item["fileName"])
                if src.exists():
                    shutil.move(str(src), str(dest))
                item["folderId"] = folder_id
        item["updatedAt"] = datetime.now().isoformat()
        return _public_image(item)


def delete_image(image_id: str) -> None:
    image_id = validate_id(image_id, "图片 ID")
    with _images_rw() as data:
        item = next((image for image in data["images"] if image.get("id") == image_id), None)
        if not item:
            raise KeyError("图片不存在")
        data["images"] = [image for image in data["images"] if image is not item]
        path = IMAGE_DIR / item["folderId"] / item["fileName"]
    shutil.rmtree(IMAGE_DIR.parent / "image-derivatives" / image_id, ignore_errors=True)
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def move_images(image_ids: list[str], folder_id: str) -> list[dict]:
    folder_id = validate_id(folder_id, "目录 ID")
    moved = []
    for image_id in image_ids:
        moved.append(update_image(image_id, folder_id=folder_id))
    return moved


def delete_images(image_ids: list[str]) -> int:
    count = 0
    for image_id in image_ids:
        try:
            delete_image(image_id)
            count += 1
        except KeyError:
            continue
    return count


def image_activity(change=None):
    # Keep frequent preview writes independent of the metadata and thumbnail cache.
    file = IMAGE_INFO_FILE.with_name("image-activity.json")
    with path_lock(IMAGE_INFO_FILE), path_lock(file):
        library = read_library()
        ids = {item["id"] for item in library["images"]}
        folders = {item["id"] for item in library["folders"]} | {"__all__"}
        data = read_json_file(file, None) if file.exists() else {}
        if not isinstance(data, dict):
            raise OSError("无法读取图片浏览记录")
        favorites = [key for key in data.get("favorites", []) if key in ids]
        history = [key for key in data.get("history", []) if key in ids]
        folder = data.get("folder")
        if folder not in folders:
            folder = None
        if change:
            key = change.id
            if change.action == "clear":
                history = []
            elif change.action in ("folder", "importFolder"):
                if key in folders and (change.action == "folder" or folder is None):
                    folder = key
            elif key not in ids:
                raise KeyError("图片不存在")
            elif change.action == "view":
                history = [key] + [item for item in history if item != key][:199]
            elif change.action == "favorite":
                if key not in favorites:
                    favorites.insert(0, key)
            else:
                favorites = [item for item in favorites if item != key]
        state = {"favorites": favorites, "history": history, "folder": folder}
        if state != data and (change or data):
            write_json_file(file, state)
        state["revision"] = hashlib.sha256(json.dumps(state).encode()).hexdigest()
        return state


def list_image_page(folder_id=None, keyword="", sort="recent", offset=0, limit=120, collection=""):
    data = read_library()
    folder_map = {folder["id"]: folder for folder in data["folders"]}
    def folder_path(folder_id):
        names, seen = [], set()
        while folder_id in folder_map and folder_id not in seen:
            seen.add(folder_id)
            folder = folder_map[folder_id]
            names.append(folder["name"])
            folder_id = folder.get("parentId")
        return " / ".join(reversed(names))
    query = keyword.strip().lower()
    items = [item for item in data["images"] if (not folder_id or item.get("folderId") == folder_id)
             and (not query or query in f"{item.get('title', '')} {item.get('originalName', '')} {item.get('description', '')} {folder_path(item.get('folderId'))}".lower())]
    if collection:
        rank = {key: i for i, key in enumerate(image_activity()[collection])}
        items = [item for item in items if item["id"] in rank]
    if sort == "name":
        items.sort(key=lambda item: (item.get("title", "").lower(), item["id"]))
    elif sort == "size":
        items.sort(key=lambda item: (item.get("fileSize", 0), item["id"]), reverse=True)
    elif collection:
        items.sort(key=lambda item: rank[item["id"]])
    else:
        items.sort(key=lambda item: (item.get("createdAt", ""), item["id"]), reverse=True)
    return {"images": [_public_image(item) for item in items[offset:offset + limit]],
            "total": len(items), "hasMore": offset + limit < len(items)}


def image_derivative_path(image_id: str, kind: str) -> tuple[Path, str]:
    if kind not in {"thumbnail", "preview", "file"}:
        raise ValueError("不支持的图片类型")
    source = image_file_path(image_id)
    version = _file_version(source)
    if kind == "file":
        return source, version
    target = safe_join(IMAGE_DIR.parent / "image-derivatives", validate_id(image_id, "图片 ID"), f"{kind}.webp")
    with path_lock(target):
        if target.is_file() and target.stat().st_mtime_ns >= source.stat().st_mtime_ns:
            return target, version
        try:
            with source.open("rb") as handle, Image.open(handle) as opened:
                # Animated formats retain playback via the original resource.
                if getattr(opened, "is_animated", False):
                    return source, version
                image = ImageOps.exif_transpose(opened)
                image.thumbnail((480, 480) if kind == "thumbnail" else (1920, 1920), Image.Resampling.LANCZOS, reducing_gap=3.0)
                _atomic_save_webp(_prepare_mode(image), target, 76 if kind == "thumbnail" else 85)
            return target, version
        except (OSError, ValueError):
            return source, version
