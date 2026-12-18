"""音频播放库接口。"""

import mimetypes
import re
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from config import AUDIO_DIR
from models.audio import AudioCategoryChange, AudioMetadataUpdate, AudioPlayInfoUpdate, ListeningImport, ListeningUpdate
from services import audio as audio_svc
from services.storage import safe_join

router = APIRouter(prefix="/api/audio", tags=["音频播放"])


@router.get("/listening")
def get_listening(revision: str = ""):
    state = audio_svc.listening_state(audio_svc.read_audio_info())
    return {"revision": revision} if state["revision"] == revision else state


@router.put("/listening")
def update_listening(body: ListeningUpdate):
    try:
        audio_svc.update_listening(body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="音频不存在") from exc
    return {"success": True}


@router.post("/listening/import")
def import_listening(body: ListeningImport):
    return audio_svc.import_listening(body)


@router.post("/scan")
def scan_and_update():
    try:
        return audio_svc.scan_and_update()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/info")
def get_audio_info():
    return audio_svc.read_audio_info()


@router.get("/file/{file_name:path}")
def get_audio_file(file_name: str, request: Request):
    try:
        file_path = safe_join(AUDIO_DIR, file_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="音频不存在")

    file_size = file_path.stat().st_size
    media_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    common_headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, max-age=3600",
        "X-Content-Type-Options": "nosniff",
    }
    range_header = request.headers.get("range")
    if not range_header:
        return FileResponse(str(file_path), media_type=media_type, headers=common_headers)

    start, end = _parse_byte_range(range_header, file_size)
    content_length = end - start + 1
    return StreamingResponse(
        _iter_file_range(file_path, start, content_length),
        status_code=206,
        media_type=media_type,
        headers={
            **common_headers,
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(content_length),
        },
    )


def _parse_byte_range(range_header: str, file_size: int) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not match or file_size <= 0:
        raise HTTPException(
            status_code=416,
            detail="无效的音频分段范围",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    start_text, end_text = match.groups()
    if not start_text and not end_text:
        raise HTTPException(status_code=416, detail="无效的音频分段范围")

    if not start_text:
        suffix_length = int(end_text)
        if suffix_length <= 0:
            raise HTTPException(status_code=416, detail="无效的音频分段范围")
        start = max(0, file_size - suffix_length)
        end = file_size - 1
    else:
        start = int(start_text)
        end = min(int(end_text), file_size - 1) if end_text else file_size - 1

    if start >= file_size or start > end:
        raise HTTPException(
            status_code=416,
            detail="音频分段超出文件范围",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    return start, end


def _iter_file_range(path: Path, start: int, length: int, chunk_size: int = 1024 * 1024):
    with path.open("rb") as media_file:
        media_file.seek(start)
        remaining = length
        while remaining > 0:
            chunk = media_file.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@router.put("/play-info")
def update_play_info(body: AudioPlayInfoUpdate):
    try:
        audio_svc.update_play_info(
            body.fileName,
            play_count=body.playCount,
            listen_duration=body.listenDuration,
            last_played=body.lastPlayed,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True}


@router.put("/metadata")
def update_metadata(body: AudioMetadataUpdate):
    try:
        return audio_svc.update_metadata(body.fileName, body.title, body.author, body.category, body.tags)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="音频不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload", status_code=201)
def upload_audio(
    file: UploadFile,
    title: str = Form(""),
    author: str = Form(""),
    category: str = Form(""),
    tags: list[str] | None = Form(None),
):
    try:
        return audio_svc.upload_audio(file.filename or "", file.file,
                                      title=title, author=author, category=category, tags=tags)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail="同名音频已存在，请重命名后上传") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="无法保存音频，请检查磁盘空间和目录权限") from exc


@router.post("/categories")
def change_category(body: AudioCategoryChange):
    try:
        return audio_svc.change_category(body.action, body.name, body.newName)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="分类不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
