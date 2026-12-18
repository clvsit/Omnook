"""视频相关路由。"""

import logging
import mimetypes
import re
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from models.video import CategoryChange, NetworkVideoCreate, PlayInfoUpdate, VideoDetailsUpdate, ViewingImport, ViewingUpdate
from services import video as video_svc, video_thumbnail, video_upload
from services.storage import UPLOAD_MAX_FILE_SIZE, copyfileobj_limited, safe_join

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/video", tags=["视频"])


@router.get("/thumbnail/{file_name:path}")
def get_video_thumbnail(file_name: str):
    try:
        path = video_thumbnail.thumbnail_path(file_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except (OSError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="封面暂时不可用",
                            headers={"Cache-Control": "no-store", "Retry-After": "300"}) from exc
    return FileResponse(path, media_type="image/jpeg",
                        headers={"Cache-Control": "private, no-cache"})


@router.post("/scan")
def scan_and_update():
    """扫描视频目录并更新 videos.json，保留已有的播放数据。"""
    try:
        result = video_svc.scan_and_update()
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))
    video_thumbnail.cleanup_thumbnail_cache(retry_failed=True)
    try:
        video_upload.cleanup_stale_uploads()
    except Exception:
        logger.exception("清理上传临时文件失败")
    return result


@router.get("/viewing")
def get_viewing(revision: str = ""):
    state = video_svc.viewing_state(video_svc.read_video_info())
    return {"revision": revision} if revision == state["revision"] else state


@router.put("/viewing")
def update_viewing(body: ViewingUpdate):
    try:
        video_svc.update_viewing(body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="视频不存在") from exc
    return {"success": True}


@router.post("/viewing/import")
def import_viewing(body: ViewingImport):
    return video_svc.import_viewing(body)


@router.get("/categories")
def get_categories(revision: str = ""):
    state = video_svc.category_state(video_svc.read_video_info())
    return {"revision": revision} if revision == state["revision"] else state


@router.post("/categories")
def change_categories(body: CategoryChange):
    try:
        return video_svc.change_categories(body)
    except video_svc.CategoryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/info")
def get_video_info():
    """读取当前视频信息 JSON。"""
    return video_svc.read_video_info()


def _reject_unlisted_video(file_name: str) -> None:
    from config import VIDEO_EXTENSIONS

    normalized = file_name.replace("\\", "/").lstrip("/")
    if not normalized or normalized.split("/", 1)[0] == ".uploads":
        raise HTTPException(status_code=404, detail="视频不存在")
    if Path(normalized).suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(status_code=404, detail="视频不存在")


@router.post("/upload")
async def upload_video(request: Request):
    """Stream one multipart file into the local video library. Do not add File()."""
    if not video_upload.upload_lock.acquire(blocking=False):
        logger.warning("已有上传进行中")
        raise HTTPException(status_code=429, detail="已有上传进行中")
    try:
        return await video_upload.receive_upload(request)
    except video_upload.UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        video_upload.upload_lock.release()


@router.get("/file/{file_name:path}")
def get_video_file(file_name: str, request: Request):
    """按需返回视频文件，避免大型媒体资源进入前端打包流程。"""
    from config import VIDEO_DIR

    _reject_unlisted_video(file_name)
    try:
        file_path = safe_join(VIDEO_DIR, file_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="视频不存在")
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
    headers = {
        **common_headers,
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Content-Length": str(content_length),
    }
    return StreamingResponse(
        _iter_file_range(file_path, start, content_length),
        status_code=206,
        media_type=media_type,
        headers=headers,
    )


def _parse_byte_range(range_header: str, file_size: int) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not match or file_size <= 0:
        raise HTTPException(
            status_code=416,
            detail="无效的视频分段范围",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    start_text, end_text = match.groups()
    if not start_text and not end_text:
        raise HTTPException(status_code=416, detail="无效的视频分段范围")

    if not start_text:
        suffix_length = int(end_text)
        if suffix_length <= 0:
            raise HTTPException(status_code=416, detail="无效的视频分段范围")
        start = max(0, file_size - suffix_length)
        end = file_size - 1
    else:
        start = int(start_text)
        end = min(int(end_text), file_size - 1) if end_text else file_size - 1

    if start >= file_size or start > end:
        raise HTTPException(
            status_code=416,
            detail="视频分段超出文件范围",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    return start, end


def _iter_file_range(path: Path, start: int, length: int, chunk_size: int = 1024 * 1024):
    with path.open("rb") as file:
        file.seek(start)
        remaining = length
        while remaining > 0:
            chunk = file.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@router.put("/details")
def update_video_details(body: VideoDetailsUpdate):
    """更新标题、作者、舞蹈和人数，不改文件名和播放记录。"""
    try:
        item = video_svc.update_video_details(
            body.fileName,
            {
                "title": body.title,
                "author": body.author,
                "dance": body.dance,
                "cast": body.cast,
                "categoryId": body.categoryId,
                "categoryRevision": body.categoryRevision,
            },
        )
    except video_svc.CategoryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "video": item}


@router.put("/play-info")
def update_play_info(body: PlayInfoUpdate):
    """更新单个视频的播放信息。"""
    try:
        video_svc.update_play_info(
            body.fileName,
            play_count=body.playCount,
            watch_duration=body.watchDuration,
            last_played=body.lastPlayed,
            width=body.width,
            height=body.height,
            displayWidth=body.displayWidth,
            displayHeight=body.displayHeight,
            duration=body.duration,
            aspectRatio=body.aspectRatio,
            orientation=body.orientation,
            orientationLabel=body.orientationLabel,
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True}


@router.post("/network")
def add_network_video(body: NetworkVideoCreate):
    try:
        item = video_svc.add_network_video(body.url, body.title, body.author)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"success": True, "video": item}


@router.delete("/local/{file_name:path}")
def delete_local_video(file_name: str):
    """删除本地视频文件、目录记录，并清掉对应封面缓存。"""
    try:
        video_svc.delete_local_video(file_name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="文件删除失败") from exc
    video_thumbnail.cleanup_thumbnail_cache()
    return {"success": True}


@router.delete("/network/{file_name}")
def delete_network_video(file_name: str):
    try:
        video_svc.delete_network_video(file_name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    video_thumbnail.cleanup_thumbnail_cache()
    return {"success": True}


@router.post("/merge-m4s")
async def merge_m4s(
    video: UploadFile = File(...),
    audio: UploadFile = File(...),
    outputName: str = Form(...),
):
    """上传 .m4s 视频和音频文件，使用 ffmpeg 合并并导出到 data/videos。"""
    from config import VIDEO_DIR

    safe_name = re.sub(r"[\\/:*?\"<>|]", "_", outputName.strip())
    if not safe_name:
        raise HTTPException(status_code=400, detail="输出文件名不能为空")
    if not safe_name.lower().endswith(".mp4"):
        safe_name += ".mp4"

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    output_path = VIDEO_DIR / safe_name

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_dir_path = Path(tmp_dir)
        video_tmp = tmp_dir_path / "video.m4s"
        audio_tmp = tmp_dir_path / "audio.m4s"

        try:
            with video_tmp.open("wb") as f:
                copyfileobj_limited(video.file, f, UPLOAD_MAX_FILE_SIZE)
            with audio_tmp.open("wb") as f:
                copyfileobj_limited(audio.file, f, UPLOAD_MAX_FILE_SIZE)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        finally:
            video.file.close()
            audio.file.close()

        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_tmp),
            "-i", str(audio_tmp),
            "-c", "copy",
            str(output_path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        except FileNotFoundError:
            raise HTTPException(
                status_code=500,
                detail="未找到 ffmpeg，请先安装 ffmpeg 并确保其在系统 PATH 中。",
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(status_code=504, detail="ffmpeg 合并超时")

        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=f"ffmpeg 合并失败: {result.stderr[-2000:] if result.stderr else '未知错误'}",
            )

    return {
        "success": True,
        "fileName": safe_name,
        "path": f"/api/video/file/{safe_name}",
    }
