"""FastAPI routes for local Whisper speech recognition."""

from __future__ import annotations

import asyncio
import json
import queue
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from config import ASR_EXTENSIONS, ASR_MAX_FILE_SIZE, ASR_UPLOAD_DIR
from services import asr as asr_service

router = APIRouter(prefix="/api/asr", tags=["音频转写"])


@router.get("/status")
def get_asr_status():
    """Return dependency/model state without forcing the model into memory."""
    return {"success": True, **asr_service.dependency_status()}


@router.post("/model/load")
async def load_asr_model():
    """Load Whisper only when the transcription tool is selected."""
    try:
        _model, _whisper, device = await asyncio.to_thread(asr_service.model_manager.get_model)
        return {
            "success": True,
            "modelLoaded": True,
            "modelState": asr_service.model_manager.state,
            "model": asr_service.dependency_status()["model"],
            "device": device,
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/model/unload")
async def unload_asr_model():
    """Release the Whisper model and its cached CUDA allocations."""
    released = await asyncio.to_thread(asr_service.model_manager.unload)
    return {
        "success": True,
        "released": released,
        "modelLoaded": False,
        "modelState": asr_service.model_manager.state,
    }


@router.post("/stream")
async def stream_transcription(
    audio: UploadFile = File(...),
    language: str = Form("zh-CN"),
    punctuation: bool = Form(True),
    normalize_numbers: bool = Form(True),
):
    """Upload an audio file and stream Whisper segments as SSE events."""
    suffix = Path(audio.filename or "audio.wav").suffix.lower()
    if suffix not in ASR_EXTENSIONS:
        raise HTTPException(status_code=415, detail="不支持的音频格式")

    ASR_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = ASR_UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"

    try:
        total_size = 0
        with temp_path.open("wb") as target:
            while chunk := await audio.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > ASR_MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="音频文件超过服务端大小限制")
                target.write(chunk)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    finally:
        await audio.close()

    job = asr_service.start_transcription(
        temp_path,
        language=language,
        punctuation=punctuation,
        normalize_numbers=normalize_numbers,
    )

    async def event_stream():
        try:
            while True:
                try:
                    event = await asyncio.to_thread(job.get, 10)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue

                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event.get("type") in {"done", "error"}:
                    break
        finally:
            job.cancel()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
