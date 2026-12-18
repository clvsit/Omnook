"""On-demand video covers, cached separately from source media."""

import hashlib
import logging
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

from config import DATA_DIR, VIDEO_DIR, VIDEO_EXTENSIONS
from services.storage import path_lock, safe_join
from services.video import read_video_info

CACHE_DIR = DATA_DIR / "video-thumbnails"
_workers = threading.BoundedSemaphore(2)
_cache_lock = threading.Lock()
_cache_name = re.compile(r"([0-9a-f]{64})(?:\.[0-9a-f]{32})?\.(jpg|failed)")
_logger = logging.getLogger(__name__)


def _thumbnail_source(file_name: str, videos: list | None = None) -> tuple[str, Path, bool]:
    """Share source validation and cache keys between generation and cleanup."""
    network = file_name.startswith("network:")
    if network:
        if videos is None:
            videos = read_video_info()["videos"]
        item = next((v for v in videos
                     if v.get("fileName") == file_name and v.get("sourceType") == "network"), None)
        if not item:
            raise FileNotFoundError("网络视频不存在")
        source = item.get("url", "")
        if urlparse(source).scheme not in {"http", "https"}:
            raise ValueError("无效的视频地址")
        identity = source
    else:
        normalized = file_name.replace("\\", "/").lstrip("/")
        if not normalized or normalized.split("/", 1)[0] == ".uploads":
            raise FileNotFoundError("视频不存在")
        path = safe_join(VIDEO_DIR, file_name)
        if not path.is_file() or path.suffix.lower() not in VIDEO_EXTENSIONS:
            raise FileNotFoundError("视频不存在")
        stat = path.stat()
        source = str(path)
        identity = f"{source}:{stat.st_size}:{stat.st_mtime_ns}"

    key = hashlib.sha256(identity.encode()).hexdigest()
    return source, CACHE_DIR / f"{key}.jpg", network


def cleanup_thumbnail_cache(*, retry_failed: bool = False) -> int:
    """Prune only owned cache files; a failed cleanup must not fail a scan/delete."""
    removed = 0
    try:
        with _cache_lock:
            if not CACHE_DIR.is_dir():
                return 0
            # Read the source directory before deleting anything. If unavailable,
            # leave the cache intact rather than treating every video as deleted.
            files = [path.name for path in VIDEO_DIR.iterdir()
                     if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS]
            videos = read_video_info()["videos"]
            files.extend(v["fileName"] for v in videos if v.get("sourceType") == "network")
            current_keys = set()
            for file_name in files:
                try:
                    _, target, _ = _thumbnail_source(file_name, videos)
                    current_keys.add(target.stem)
                except (FileNotFoundError, ValueError):
                    continue

            now = time.time()
            for path in CACHE_DIR.iterdir():
                match = _cache_name.fullmatch(path.name)
                if not match or path.is_symlink() or not path.is_file():
                    continue
                try:
                    age = now - path.stat().st_mtime
                    temporary = path.stem != match[1]
                    # Young temporary files may belong to a running FFmpeg.
                    stale = age > 3600 if temporary else (
                        match[1] not in current_keys
                        or (path.suffix == ".failed" and (retry_failed or age >= 300))
                    )
                    if stale:
                        path.unlink(missing_ok=True)
                        removed += 1
                except OSError:
                    _logger.warning("Could not remove video cover cache %s", path, exc_info=True)
    except OSError:
        _logger.warning("Could not clean video cover cache", exc_info=True)
    return removed


def thumbnail_path(file_name: str) -> Path:
    source, target, network = _thumbnail_source(file_name)
    with path_lock(target):
        # A source may have changed or been removed while this request waited.
        if _thumbnail_source(file_name)[1] != target:
            raise RuntimeError("视频已更新，请重试")
        if target.is_file() and target.stat().st_size:
            return target
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        failure = target.with_suffix(".failed")
        if failure.exists() and time.time() - failure.stat().st_mtime < 300:
            raise RuntimeError("封面暂时不可用")
        temporary = target.with_name(f"{target.stem}.{uuid.uuid4().hex}.jpg")
        try:
            with _workers:
                # Short clips may have no frame at 2s; retry their first frame.
                for seek in ("2", "0"):
                    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
                    if network:
                        command += ["-protocol_whitelist", "http,https,tcp,tls,crypto", "-rw_timeout", "10000000"]
                    command += ["-ss", seek, "-i", source, "-map", "0:v:0", "-frames:v", "1",
                                "-vf", "scale=320:320:force_original_aspect_ratio=decrease",
                                "-q:v", "4", "-threads", "1", str(temporary)]
                    result = subprocess.run(command, capture_output=True, timeout=20,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    if result.returncode == 0 and temporary.exists() and temporary.stat().st_size:
                        with _cache_lock:
                            # Do not republish an obsolete cover after cleanup.
                            if _thumbnail_source(file_name)[1] != target:
                                raise RuntimeError("视频已更新，请重试")
                            os.replace(temporary, target)
                            failure.unlink(missing_ok=True)
                        return target
            raise RuntimeError("无法提取视频封面")
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            with _cache_lock:
                try:
                    if _thumbnail_source(file_name)[1] == target:
                        failure.touch()
                except (FileNotFoundError, ValueError):
                    pass
            raise RuntimeError("无法提取视频封面") from exc
        finally:
            temporary.unlink(missing_ok=True)
