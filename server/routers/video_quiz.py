"""视频问答题库和媒体路由。"""

import mimetypes
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from services import video_quiz as quiz_svc

router = APIRouter(prefix="/api/video-quiz", tags=["视频问答"])


class PrepareVideoQuizRequest(BaseModel):
    fileName: str


@router.get("/catalog")
def get_catalog():
    return quiz_svc.list_quizzes()


@router.get("/generator/status")
def get_generator_status():
    return quiz_svc.generator_status()


@router.post("/prepare")
def prepare_video_quiz(body: PrepareVideoQuizRequest):
    try:
        return quiz_svc.prepare_video_quiz(body.fileName)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/jobs/{job_id}")
def get_generation_job(job_id: str):
    try:
        return quiz_svc.get_job(job_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{run_id}")
def get_quiz(run_id: str):
    try:
        return quiz_svc.load_quiz(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{run_id}/media/{media_path:path}")
def get_quiz_media(run_id: str, media_path: str, request: Request):
    try:
        run_dir = quiz_svc.get_run_dir(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    target = (run_dir / media_path).resolve()
    try:
        target.relative_to(run_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="非法媒体路径") from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="媒体文件不存在")

    media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if not media_type.startswith("video/"):
        return FileResponse(str(target), media_type=media_type, headers={"Cache-Control": "private, max-age=3600"})

    size = target.stat().st_size
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600"}
    range_header = request.headers.get("range")
    if not range_header:
        return FileResponse(str(target), media_type=media_type, headers=headers)

    start, end = _parse_range(range_header, size)
    length = end - start + 1
    return StreamingResponse(
        _iter_range(target, start, length),
        status_code=206,
        media_type=media_type,
        headers={
            **headers,
            "Content-Range": f"bytes {start}-{end}/{size}",
            "Content-Length": str(length),
        },
    )


def _parse_range(value: str, size: int) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", value.strip())
    if not match or size <= 0:
        raise HTTPException(status_code=416, detail="无效的媒体分段范围")
    start_text, end_text = match.groups()
    if not start_text:
        suffix = int(end_text or 0)
        if suffix <= 0:
            raise HTTPException(status_code=416, detail="无效的媒体分段范围")
        start, end = max(0, size - suffix), size - 1
    else:
        start = int(start_text)
        end = min(int(end_text), size - 1) if end_text else size - 1
    if start >= size or start > end:
        raise HTTPException(
            status_code=416,
            detail="媒体分段超出文件范围",
            headers={"Content-Range": f"bytes */{size}"},
        )
    return start, end


def _iter_range(path: Path, start: int, length: int, chunk_size: int = 1024 * 1024):
    with path.open("rb") as file:
        file.seek(start)
        remaining = length
        while remaining > 0:
            chunk = file.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
