"""Shared filesystem helpers: atomic JSON I/O, path safety, upload limits."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, TypeVar

from config import DATA_DIR

T = TypeVar("T")

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")

# Default caps (bytes). Override via env when needed.
IMAGE_MAX_FILE_SIZE = max(1, int(os.getenv("IMAGE_MAX_FILE_MB", "20"))) * 1024 * 1024
UPLOAD_MAX_FILE_SIZE = max(1, int(os.getenv("UPLOAD_MAX_FILE_MB", "2048"))) * 1024 * 1024
GALLERY_MAX_FILES = max(1, int(os.getenv("GALLERY_MAX_FILES", "50")))

_locks_guard = threading.Lock()
_path_locks: dict[str, threading.RLock] = {}


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _lock_for(path: Path) -> threading.RLock:
    key = str(path.resolve()) if path.exists() or path.parent.exists() else str(path)
    # Prefer resolved parent + name so missing files still share a stable key.
    try:
        key = str((path.parent.resolve() / path.name))
    except OSError:
        key = str(path)
    with _locks_guard:
        lock = _path_locks.get(key)
        if lock is None:
            lock = threading.RLock()
            _path_locks[key] = lock
        return lock


@contextmanager
def path_lock(path: Path) -> Iterator[None]:
    lock = _lock_for(path)
    with lock:
        yield


def validate_id(value: str, label: str = "ID") -> str:
    text = (value or "").strip()
    if not SAFE_ID_RE.fullmatch(text):
        raise ValueError(f"非法{label}")
    return text


def validate_filename(value: str, label: str = "文件名") -> str:
    text = (value or "").strip()
    if not text or text in {".", ".."} or not SAFE_FILENAME_RE.fullmatch(text):
        raise ValueError(f"非法{label}")
    return text


def safe_join(root: Path, *parts: str) -> Path:
    """Join under root and reject path traversal."""
    root_resolved = root.resolve()
    candidate = root_resolved
    for part in parts:
        if part is None:
            raise ValueError("非法路径")
        text = str(part).strip()
        if not text or text in {".", ".."}:
            raise ValueError("非法路径")
        # Disallow absolute fragments and empty segments after split.
        normalized = text.replace("\\", "/")
        if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
            raise ValueError("非法路径")
        for segment in normalized.split("/"):
            if not segment or segment in {".", ".."}:
                raise ValueError("非法路径")
            candidate = candidate / segment
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError("非法路径") from exc
    return resolved


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    """Write text via temp file + os.replace to avoid truncated JSON on crash."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def read_json_file(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default
    return data


def write_json_file(path: Path, data: Any) -> None:
    ensure_data_dir()
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))


@contextmanager
def locked_json(path: Path, default: Any) -> Iterator[Any]:
    """Hold the path lock for a full read-modify-write cycle.

    Yields the loaded JSON value. Mutate it in place; it is written back on
    clean exit. Raise to skip writing.
    """
    with path_lock(path):
        data = read_json_file(path, default)
        yield data
        write_json_file(path, data)


def mutate_json(path: Path, default: Any, mutator: Callable[[Any], T]) -> T:
    with locked_json(path, default) as data:
        return mutator(data)


async def read_upload_limited(upload_file, max_size: int) -> bytes:
    """Read an UploadFile/ SpooledTemporaryFile with a hard size cap."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload_file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_size:
            raise ValueError(f"文件过大，上限 {max_size // (1024 * 1024)}MB")
        chunks.append(chunk)
    return b"".join(chunks)


def copyfileobj_limited(src, dst, max_size: int, chunk_size: int = 1024 * 1024) -> int:
    """Copy a binary stream with a size cap. Returns bytes written."""
    total = 0
    while True:
        chunk = src.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_size:
            raise ValueError(f"文件过大，上限 {max_size // (1024 * 1024)}MB")
        dst.write(chunk)
    return total
