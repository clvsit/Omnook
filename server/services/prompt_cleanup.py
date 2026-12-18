"""Preview and explicitly delete assets belonging to nonexistent Prompts."""

import hashlib
import json
import os
import secrets
import shutil
import stat
import threading
import time
from pathlib import Path

from services import prompt
from services.storage import path_lock, validate_id

_scans = {}
_scan_lock = threading.Lock()
_SCAN_TTL = 30 * 60
_MAX_SCANS = 16


def _live_ids():
    # Destructive operations must not use read_json_file's empty-data fallback.
    try:
        data = json.loads(prompt.PROMPTS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("prompts"), list):
            raise ValueError()
        result = set()
        for item in data["prompts"]:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise ValueError()
            prompt_id = validate_id(item["id"])
            result.add(prompt_id.casefold() if os.name == 'nt' else prompt_id)
        return result
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError("Prompt 数据不存在、无法读取或格式异常，已停止清理；请先恢复数据后重试") from exc


def _is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _check_path(path, root):
    """Check the final absolute target and reject links/junctions in its ancestry."""
    path.absolute().relative_to(root.absolute())
    current = path
    while True:
        if _is_link(current.lstat()):
            raise ValueError("包含符号链接或目录联接，已跳过")
        if current == root:
            break
        current = current.parent
    path.resolve().relative_to(root.resolve())


def _snapshot(path, root):
    _check_path(path, root)
    digest = hashlib.sha256()
    byte_count = file_count = 0
    pending = [path]
    while pending:
        current = pending.pop()
        info = current.lstat()
        if _is_link(info):
            raise ValueError("包含符号链接或目录联接，已跳过")
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise ValueError("包含非普通文件，已跳过")
        digest.update(repr((str(current.relative_to(path)), info.st_mode, info.st_size,
                            info.st_mtime_ns, info.st_ctime_ns, info.st_ino)).encode("utf-8"))
        if stat.S_ISDIR(info.st_mode):
            pending.extend(sorted(current.iterdir(), reverse=True))
        else:
            byte_count += info.st_size
            file_count += 1
    return {"fingerprint": digest.hexdigest(), "bytes": byte_count, "fileCount": file_count}


def _asset_roots():
    return [
        (prompt.PROMPT_IMAGES_DIR, prompt.PROMPT_IMAGES_DIR, "prompts", True, prompt.IMAGE_EXTENSIONS),
        (prompt.PROMPT_COMPRESSED_IMAGES_DIR, prompt.PROMPT_COMPRESSED_IMAGES_DIR, "prompts-compressed", True, {".webp"}),
        (prompt.PROMPT_THUMBNAILS_DIR, prompt.PROMPT_THUMBNAILS_DIR / "gallery", "prompts-thumbnails/gallery", True, set()),
        (prompt.PROMPT_THUMBNAILS_DIR, prompt.PROMPT_THUMBNAILS_DIR / "covers", "prompts-thumbnails/covers", False, {".webp"}),
    ]


def scan_orphan_assets():
    entries, warnings = [], []
    with path_lock(prompt.PROMPTS_FILE):
        live_ids = _live_ids()
        for root, directory, label, allow_dirs, extensions in _asset_roots():
            try:
                if not directory.exists() and not directory.is_symlink():
                    continue
                _check_path(directory, root)
                children = sorted(directory.iterdir())
            except (OSError, ValueError) as exc:
                warnings.append({"path": label, "error": str(exc)})
                continue
            for path in children:
                display_path = f"{label}/{path.name}"
                try:
                    info = path.lstat()
                    if _is_link(info):
                        raise ValueError("符号链接或目录联接，已跳过")
                    is_dir = stat.S_ISDIR(info.st_mode)
                    if is_dir and not allow_dirs:
                        continue
                    if not is_dir and path.suffix.lower() not in extensions:
                        continue
                    try:
                        prompt_id = validate_id(path.name if is_dir else path.stem)
                    except ValueError:
                        continue  # Leave unrelated files and unrecognized names alone.
                    if (prompt_id.casefold() if os.name == 'nt' else prompt_id) in live_ids:
                        continue
                    snapshot = _snapshot(path, root)
                    entries.append({"promptId": prompt_id, "path": display_path, "kind": "directory" if is_dir else "file",
                                    "_path": path, "_root": root, **snapshot})
                except (OSError, ValueError) as exc:
                    warnings.append({"path": display_path, "error": str(exc)})
    groups = {}
    for entry in entries:
        group = groups.setdefault(entry["promptId"], {"promptId": entry["promptId"], "paths": [], "bytes": 0, "fileCount": 0})
        group["paths"].append({key: entry[key] for key in ("path", "kind", "bytes", "fileCount")})
        group["bytes"] += entry["bytes"]
        group["fileCount"] += entry["fileCount"]
    scan_id = secrets.token_urlsafe(24)
    with _scan_lock:
        now = time.monotonic()
        for key in list(_scans):
            if now - _scans[key]["created"] > _SCAN_TTL:
                del _scans[key]
        while len(_scans) >= _MAX_SCANS:
            del _scans[next(iter(_scans))]
        _scans[scan_id] = {"created": now, "entries": entries, "dataFile": prompt.PROMPTS_FILE.resolve()}
    return {"scanId": scan_id, "items": list(groups.values()), "totalBytes": sum(item["bytes"] for item in entries),
            "fileCount": sum(item["fileCount"] for item in entries), "entryCount": len(entries), "warnings": warnings}


def delete_orphan_assets(scan_id):
    with _scan_lock:
        scan = _scans.pop(scan_id, None)
    if not scan or time.monotonic() - scan["created"] > _SCAN_TTL or scan["dataFile"] != prompt.PROMPTS_FILE.resolve():
        raise ValueError("扫描结果已过期或已使用，请重新扫描")
    deleted, skipped, failed = [], [], []
    with path_lock(prompt.PROMPTS_FILE):
        live_ids = _live_ids()
        for entry in scan["entries"]:
            public = {key: entry[key] for key in ("promptId", "path", "bytes", "fileCount")}
            if (entry["promptId"].casefold() if os.name == 'nt' else entry["promptId"]) in live_ids:
                skipped.append({**public, "error": "Prompt 已恢复，已保留文件"})
                continue
            try:
                current = _snapshot(entry["_path"], entry["_root"])
            except (OSError, ValueError) as exc:
                skipped.append({**public, "error": f"无法核对或文件已变化，已跳过：{exc}"})
                continue
            if current["fingerprint"] != entry["fingerprint"]:
                skipped.append({**public, "error": "扫描后文件已变化，请重新扫描"})
                continue
            try:
                # Recheck the resolved absolute target immediately before deletion.
                _check_path(entry["_path"], entry["_root"])
                if entry["kind"] == "directory":
                    shutil.rmtree(entry["_path"])
                else:
                    entry["_path"].unlink()
                deleted.append(public)
            except (OSError, ValueError) as exc:
                failed.append({**public, "error": f"删除失败，请重新扫描后重试：{exc}"})
    return {"deleted": deleted, "skipped": skipped, "failed": failed,
            "deletedBytes": sum(item["bytes"] for item in deleted), "fileCount": sum(item["fileCount"] for item in deleted)}
