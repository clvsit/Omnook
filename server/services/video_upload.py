"""Stream one local video into data/videos without Starlette's multipart spool."""

from __future__ import annotations

import errno
import logging
import shutil
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import anyio
from multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import ClientDisconnect, Request

from config import VIDEO_DIR, VIDEO_EXTENSIONS, VIDEO_UPLOAD_MAX_BYTES
from services.storage import safe_join
from services.video import catalog_fields, upsert_local_video
from services.video_probe import file_fingerprint, probe_video

logger = logging.getLogger(__name__)

upload_lock = threading.BoundedSemaphore(1)
_inflight_guard = threading.Lock()
_inflight: set[str] = set()

_DEVICE_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}
_BROWSER_EXTENSIONS = {".mp4", ".mov", ".webm"}
_BROWSER_CODECS = {"h264", "avc", "vp8", "vp9", "av1"}
_DISK_HEADROOM = 64 * 1024 * 1024
_OVERHEAD = 1024 * 1024
_STALE_SECONDS = 6 * 3600


class UploadRejected(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _limit_message() -> str:
    return f"文件过大，上限 {VIDEO_UPLOAD_MAX_BYTES // (1024 * 1024)}MB"


def sanitize_upload_name(filename: str) -> tuple[str, str]:
    """Return a library stem and extension. Raises ValueError with a Chinese detail."""
    raw = (filename or "").strip()
    if not raw:
        raise ValueError("没有文件名")
    base = raw.replace("\\", "/").split("/")[-1].strip()
    if not base or base in {".", ".."}:
        raise ValueError("非法文件名")
    cleaned = []
    for char in base:
        if ord(char) < 32:
            continue
        cleaned.append("_" if char in '<>:"/\\|?*' else char)
    text = "".join(cleaned).strip().rstrip(".")
    if not text or text in {".", ".."}:
        raise ValueError("非法文件名")
    suffix = Path(text).suffix.lower()
    stem = Path(text).stem.strip().rstrip(".")
    if suffix not in VIDEO_EXTENSIONS:
        raise ValueError("只支持 mp4、mov、avi、wmv、flv、mkv 和 webm")
    if len(stem) > 120:
        stem = stem[:120].strip().rstrip(".")
    if not stem or stem.casefold() in {name.casefold() for name in _DEVICE_NAMES}:
        raise ValueError("非法文件名")
    return stem, suffix


def allocate_video_path(stem: str, suffix: str) -> Path:
    """Pick a non-existing root path. Never overwrites."""
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    first = safe_join(VIDEO_DIR, f"{stem}{suffix}")
    if not first.exists():
        return first
    for number in range(2, 1000):
        candidate = safe_join(VIDEO_DIR, f"{stem} {number}{suffix}")
        if not candidate.exists():
            return candidate
    raise UploadRejected(400, "同名文件过多")


def cleanup_stale_uploads(max_age_s: int = _STALE_SECONDS) -> int:
    root = VIDEO_DIR / ".uploads"
    if not root.is_dir():
        return 0
    now = time.time()
    removed = 0
    with _inflight_guard:
        busy = set(_inflight)
    for path in root.iterdir():
        if not path.is_file() or path.name in busy:
            continue
        try:
            if now - path.stat().st_mtime <= max_age_s:
                continue
            path.unlink()
            removed += 1
        except OSError:
            logger.warning("没能清理上传临时文件 %s", path.name)
    return removed


def _mark(name: str) -> None:
    with _inflight_guard:
        _inflight.add(name)


def _unmark(name: str) -> None:
    with _inflight_guard:
        _inflight.discard(name)


def _decode(value: bytes, charset: str) -> str:
    try:
        return value.decode(charset)
    except (LookupError, UnicodeDecodeError):
        return value.decode("utf-8", "replace")


def _boundary(content_type: str | None) -> bytes:
    if not content_type:
        raise UploadRejected(400, "没有文件名")
    _kind, params = parse_options_header(content_type.encode("latin-1", "replace"))
    boundary = params.get(b"boundary")
    if not boundary:
        raise UploadRejected(400, "没有文件名")
    return boundary


def _check_room(request: Request) -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(VIDEO_DIR).free
    raw = request.headers.get("content-length")
    if raw:
        try:
            declared = int(raw)
        except ValueError:
            declared = None
        if declared is not None and declared > VIDEO_UPLOAD_MAX_BYTES + _OVERHEAD:
            raise UploadRejected(400, _limit_message())
        if declared is not None and free < declared + _DISK_HEADROOM:
            raise UploadRejected(507, "磁盘空间不足")
        return
    if free < _DISK_HEADROOM:
        raise UploadRejected(507, "磁盘空间不足")


def _open_sink(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    return path.open("wb")


def _write_chunk(handle, chunk: bytes, written: int) -> None:
    handle.write(chunk)
    step = _DISK_HEADROOM
    if written // step != (written + len(chunk)) // step:
        if shutil.disk_usage(VIDEO_DIR).free < step:
            raise OSError(errno.ENOSPC, "磁盘空间不足")


def _close_handle(handle) -> None:
    handle.close()


def _unlink(path: Path) -> None:
    path.unlink(missing_ok=True)


def playback_warnings(suffix: str, metadata: dict) -> list[str]:
    if metadata.get("probeStatus") == "error":
        return ["已入库，但没有读取到媒体信息。本功能不转码。"]
    extension_ok = suffix in _BROWSER_EXTENSIONS
    codec = str(metadata.get("videoCodec") or "").lower()
    codec_ok = codec in _BROWSER_CODECS
    if extension_ok and codec_ok:
        return []
    label = suffix.lstrip(".").upper() if not extension_ok else (codec or "未知编码")
    return [f"已入库，浏览器可能无法直接播放 {label}；本功能不转码。"]


def _probe_failure_detail(exc: Exception) -> str:
    text = str(exc).strip()
    if "没有视频流" in text:
        return "文件里没有可识别的视频流"
    line = text.splitlines()[-1] if text else "文件里没有可识别的视频流"
    return line[:500]


def _error_metadata(message: str) -> dict:
    return {
        "probeStatus": "error",
        "orientation": "unknown",
        "orientationLabel": "未知",
        "metadataError": message[:500],
    }


class _PartWriter:
    def __init__(self):
        self.charset = "utf-8"
        self._header_name = b""
        self._header_value = b""
        self._headers: list[tuple[bytes, bytes]] = []
        self.pending = bytearray()
        self.handle = None
        self.path: Path | None = None
        self.size = 0
        self.stem = ""
        self.suffix = ""
        self.original_name = ""
        self.saw_file = False
        self.declared_size = None
        self.fields: dict[str, str] = {}
        self._text: bytearray | None = None
        self._text_name = ""

    def callbacks(self) -> dict:
        return {
            "on_part_begin": self.on_part_begin,
            "on_part_data": self.on_part_data,
            "on_part_end": self.on_part_end,
            "on_header_field": self.on_header_field,
            "on_header_value": self.on_header_value,
            "on_header_end": self.on_header_end,
            "on_headers_finished": self.on_headers_finished,
            "on_end": lambda: None,
        }

    def on_part_begin(self) -> None:
        self._header_name = b""
        self._header_value = b""
        self._headers = []

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_name += data[start:end]

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_value += data[start:end]

    def on_header_end(self) -> None:
        self._headers.append((self._header_name.lower(), self._header_value))
        self._header_name = b""
        self._header_value = b""

    def on_headers_finished(self) -> None:
        self._text = None
        self._text_name = ""
        disposition = b""
        for name, value in self._headers:
            if name == b"content-disposition":
                disposition = value
        _kind, options = parse_options_header(disposition)
        field = _decode(options.get(b"name", b""), self.charset)
        filename = options.get(b"filename")
        if filename is None:
            if field in {"title", "author", "dance", "cast"}:
                self._text = bytearray()
                self._text_name = field
            return
        if self.saw_file:
            raise UploadRejected(400, "一次只能上传一个视频")
        if field != "file":
            raise UploadRejected(400, "没有文件名")
        original = _decode(filename, self.charset)
        self.original_name = original.replace("\\", "/").split("/")[-1]
        try:
            self.stem, self.suffix = sanitize_upload_name(original)
        except ValueError as exc:
            raise UploadRejected(400, str(exc)) from exc
        self.saw_file = True
        logger.info("开始上传 basename=%s size=%s", self.original_name, self.declared_size)
        self.path = VIDEO_DIR / ".uploads" / f"{uuid.uuid4().hex}{self.suffix}"
        _mark(self.path.name)

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        chunk = data[start:end]
        if self._text is not None:
            if len(self._text) + len(chunk) > 4096:
                raise UploadRejected(400, "填写内容过长")
            self._text.extend(chunk)
            return
        if not self.saw_file or self.path is None:
            return
        if not chunk:
            return
        if self.size + len(self.pending) + len(chunk) > VIDEO_UPLOAD_MAX_BYTES:
            raise UploadRejected(400, _limit_message())
        self.pending.extend(chunk)

    def on_part_end(self) -> None:
        if self._text is None:
            return
        self.fields[self._text_name] = _decode(bytes(self._text), self.charset).strip()
        self._text = None
        self._text_name = ""

    async def flush(self) -> None:
        if not self.pending:
            return
        if self.handle is None:
            self.handle = await anyio.to_thread.run_sync(_open_sink, self.path)
        chunk = bytes(self.pending)
        self.pending.clear()
        written = self.size
        await anyio.to_thread.run_sync(_write_chunk, self.handle, chunk, written)
        self.size += len(chunk)

    async def discard(self) -> None:
        self.pending.clear()
        handle = self.handle
        self.handle = None
        if handle is not None:
            await anyio.to_thread.run_sync(_close_handle, handle)
        path = self.path
        self.path = None
        if path is not None:
            _unmark(path.name)
            await anyio.to_thread.run_sync(_unlink, path)


async def _probe(path: Path) -> dict:
    try:
        return await anyio.to_thread.run_sync(probe_video, path, 45)
    except FileNotFoundError:
        return _error_metadata("未找到 ffprobe")
    except RuntimeError as exc:
        raise UploadRejected(422, _probe_failure_detail(exc)) from exc


async def receive_upload(request: Request) -> dict:
    """Parse multipart field `file` once into VIDEO_DIR/.uploads, then publish it.

    The caller must already hold upload_lock. This function does not call request.form().
    """
    started = time.perf_counter()
    try:
        removed = cleanup_stale_uploads()
        if removed:
            logger.info("清理了 %s 个过期上传临时文件", removed)
    except Exception:
        logger.exception("清理上传临时文件失败")

    _check_room(request)
    content_type = request.headers.get("content-type")
    boundary = _boundary(content_type)
    _kind, params = parse_options_header((content_type or "").encode("latin-1", "replace"))
    state = _PartWriter()
    state.declared_size = request.headers.get("content-length")
    charset = params.get(b"charset", b"utf-8")
    state.charset = charset.decode("latin-1") if isinstance(charset, bytes) else str(charset)
    parser = MultipartParser(boundary, state.callbacks())
    try:
        async for chunk in request.stream():
            parser.write(chunk)
            await state.flush()
        parser.finalize()
        await state.flush()
        if state.handle is not None:
            await anyio.to_thread.run_sync(_close_handle, state.handle)
            state.handle = None
    except UploadRejected:
        await state.discard()
        logger.warning("上传被拒绝")
        raise
    except ClientDisconnect:
        await state.discard()
        logger.warning("上传连接断开")
        raise
    except OSError as exc:
        await state.discard()
        if exc.errno == errno.ENOSPC:
            logger.warning("上传磁盘已满")
            raise UploadRejected(507, "磁盘空间不足") from exc
        logger.exception("上传写入失败")
        raise

    if not state.saw_file or state.path is None:
        raise UploadRejected(400, "没有文件名")
    try:
        details = catalog_fields(state.original_name, state.fields)
    except ValueError as exc:
        await state.discard()
        raise UploadRejected(400, str(exc)) from exc
    if state.size <= 0:
        await state.discard()
        raise UploadRejected(400, "文件是空的")

    temp_path = state.path
    try:
        metadata = await _probe(temp_path)
    except UploadRejected:
        await state.discard()
        logger.warning("上传没有可识别的视频流")
        raise

    try:
        destination = allocate_video_path(state.stem, state.suffix)
        await anyio.to_thread.run_sync(temp_path.replace, destination)
    except UploadRejected:
        await state.discard()
        raise
    except OSError as exc:
        await state.discard()
        if exc.errno == errno.ENOSPC:
            raise UploadRejected(507, "磁盘空间不足") from exc
        logger.exception("上传写入失败")
        raise
    _unmark(temp_path.name)
    state.path = None
    fingerprint = await anyio.to_thread.run_sync(file_fingerprint, destination)
    record = {
        **metadata,
        **fingerprint,
        "metadataScannedAt": datetime.now(timezone.utc).isoformat(),
    }
    try:
        video = upsert_local_video(destination.name, {**record, **details})
    except Exception as exc:
        logger.exception("视频已落盘但目录未更新 %s", destination.name)
        raise UploadRejected(500, "文件已写入磁盘，目录未更新，请扫描媒体目录") from exc

    renamed = None
    if state.original_name != destination.name:
        renamed = {"from": state.original_name, "to": destination.name}
    warnings = playback_warnings(state.suffix, metadata)
    elapsed = int((time.perf_counter() - started) * 1000)
    logger.info(
        "上传成功 file=%s bytes=%s ms=%s probe=%s",
        destination.name,
        state.size,
        elapsed,
        metadata.get("probeStatus"),
    )
    return {"success": True, "renamed": renamed, "warnings": warnings, "video": video}
