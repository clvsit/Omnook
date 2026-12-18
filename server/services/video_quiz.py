"""视频观察题库的发现与读取。"""

import os
import json
import subprocess
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

from config import MODEL_CONFIG, PROJECT_ROOT, VIDEO_DIR, VIDEO_EXTENSIONS, VIDEO_QUIZ_DIR


_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-quiz")
_JOB_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_ACTIVE_BY_VIDEO: dict[str, str] = {}


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"题库读取失败: {path.name}") from exc
    if not isinstance(data, dict):
        raise ValueError("题库格式不正确")
    return data


def get_run_dir(run_id: str) -> Path:
    """解析并约束题库目录，防止访问 data 目录之外的文件。"""
    if not run_id or any(char not in "0123456789_" for char in run_id):
        raise ValueError("非法题库编号")
    root = VIDEO_QUIZ_DIR.resolve()
    run_dir = (VIDEO_QUIZ_DIR / run_id).resolve()
    try:
        run_dir.relative_to(root)
    except ValueError as exc:
        raise ValueError("非法题库路径") from exc
    if not run_dir.is_dir():
        raise FileNotFoundError("题库不存在")
    return run_dir


def _is_ready(data: dict) -> bool:
    return data.get("status") == "completed" and bool(data.get("questions")) and bool(data.get("clips"))


def list_quizzes() -> dict:
    VIDEO_QUIZ_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for quiz_file in VIDEO_QUIZ_DIR.glob("*/quiz.json"):
        try:
            data = _read_json(quiz_file)
        except ValueError:
            continue
        if not _is_ready(data):
            continue
        items.append(
            {
                "id": quiz_file.parent.name,
                "title": data.get("title") or "未命名视频题库",
                "topic": data.get("request", {}).get("topic") or "视频观察",
                "generatedAt": data.get("generatedAt"),
                "questionCount": len(data.get("questions", [])),
                "clipCount": len(data.get("clips", [])),
                "isAggregate": bool(data.get("isAggregate")),
            }
        )
    aggregate_items = [item for item in items if item["isAggregate"]]
    if aggregate_items:
        items = aggregate_items
    for item in items:
        item.pop("isAggregate", None)
    items.sort(key=lambda item: item.get("generatedAt") or "", reverse=True)
    return {"quizzes": items, "total": len(items)}


def find_quiz_for_video(file_name: str) -> str | None:
    """返回最近一个包含指定原视频的已完成题库。"""
    candidates = sorted(
        VIDEO_QUIZ_DIR.glob("*/quiz.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for quiz_file in candidates:
        try:
            data = _read_json(quiz_file)
        except ValueError:
            continue
        if not _is_ready(data):
            continue
        if any(clip.get("sourceVideo") == file_name for clip in data.get("clips", [])):
            return quiz_file.parent.name
    return None


def find_clips_run_for_video(file_name: str) -> Path | None:
    """查找已有片段但尚未完成出题的最近一次运行。"""
    candidates = sorted(
        VIDEO_QUIZ_DIR.glob("*/quiz.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for quiz_file in candidates:
        try:
            data = _read_json(quiz_file)
        except ValueError:
            continue
        if data.get("status") != "clips_ready" or not data.get("clips"):
            continue
        if any(clip.get("sourceVideo") == file_name for clip in data.get("clips", [])):
            return quiz_file.parent
    return None


def _model_settings() -> dict:
    settings = MODEL_CONFIG.get("models", {}).get("video_quiz", {})
    return settings if isinstance(settings, dict) else {}


def generator_status() -> dict:
    settings = _model_settings()
    model = os.getenv("VIDEO_QUIZ_MODEL") or str(settings.get("model") or "").strip()
    return {
        "configured": bool(model),
        "model": model or None,
        "baseUrl": os.getenv("VIDEO_QUIZ_BASE_URL") or settings.get("baseUrl"),
        "maxConcurrentJobs": 1,
    }


def _resolve_video(file_name: str) -> Path:
    if not file_name or Path(file_name).name != file_name:
        raise ValueError("非法视频文件名")
    video_root = VIDEO_DIR.resolve()
    video_path = (VIDEO_DIR / file_name).resolve()
    if video_path.parent != video_root:
        raise ValueError("非法视频路径")
    if video_path.suffix.lower() not in VIDEO_EXTENSIONS or not video_path.is_file():
        raise FileNotFoundError("视频不存在")
    return video_path


def prepare_video_quiz(file_name: str) -> dict:
    """复用已有结果，或排队为单个视频截取片段和关键帧。"""
    _resolve_video(file_name)
    existing = find_quiz_for_video(file_name)
    if existing:
        return {"status": "ready", "quizId": existing, "reused": True, "fileName": file_name}

    clipped_run = find_clips_run_for_video(file_name)
    if clipped_run:
        return {
            "status": "clips_ready",
            "fileName": file_name,
            "runId": clipped_run.name,
            "reused": True,
            "detail": "已经存在可供后续视觉分析的片段和关键帧。",
        }

    with _JOB_LOCK:
        active_id = _ACTIVE_BY_VIDEO.get(file_name)
        active = _JOBS.get(active_id) if active_id else None
        if active and active.get("status") in {"queued", "processing"}:
            return _public_job(active)

        job_id = uuid.uuid4().hex
        job = {
            "jobId": job_id,
            "status": "queued",
            "fileName": file_name,
            "detail": "等待截取视频片段",
        }
        _JOBS[job_id] = job
        _ACTIVE_BY_VIDEO[file_name] = job_id
        _EXECUTOR.submit(_run_extraction_job, job_id, file_name)
        return _public_job(job)


def get_job(job_id: str) -> dict:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise FileNotFoundError("生成任务不存在或服务已经重启")
        return _public_job(job)


def _public_job(job: dict) -> dict:
    return {key: value for key, value in job.items() if key in {"jobId", "status", "fileName", "detail", "quizId", "runId", "reused"}}


def _update_job(job_id: str, **updates) -> None:
    with _JOB_LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(updates)


def _run_extraction_job(job_id: str, file_name: str) -> None:
    _update_job(job_id, status="processing", detail="正在随机截取片段并提取关键帧")
    command = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "generate_video_quiz.py"),
        "--video-name",
        file_name,
        "--clips",
        "2",
        "--clip-duration",
        "10",
        "--frames-per-clip",
        "2",
        "--dry-run",
    ]
    try:
        result = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "生成失败").strip()[-1800:]
            raise RuntimeError(detail)
        clipped_run = find_clips_run_for_video(file_name)
        if not clipped_run:
            raise RuntimeError("FFmpeg 已执行，但没有找到生成的片段清单")
        _update_job(
            job_id,
            status="clips_ready",
            detail="片段和关键帧已经准备完成，可稍后进行视觉分析",
            runId=clipped_run.name,
            reused=False,
        )
    except subprocess.TimeoutExpired:
        _update_job(job_id, status="error", detail="生成超时，请稍后重试")
    except (OSError, RuntimeError) as exc:
        _update_job(job_id, status="error", detail=str(exc))
    finally:
        with _JOB_LOCK:
            if _ACTIVE_BY_VIDEO.get(file_name) == job_id:
                _ACTIVE_BY_VIDEO.pop(file_name, None)


def _stored_media_location(run_dir: Path, stored_path: str) -> tuple[str, str]:
    """返回媒体所属运行编号和运行目录内路径，支持组合题库引用其他运行。"""
    media_path = (PROJECT_ROOT / stored_path).resolve()
    quiz_root = VIDEO_QUIZ_DIR.resolve()
    try:
        relative = media_path.relative_to(quiz_root)
    except ValueError as exc:
        raise ValueError("题库包含非法媒体路径") from exc
    if len(relative.parts) < 2:
        raise ValueError("题库媒体路径不完整")
    if not media_path.is_file():
        raise FileNotFoundError(f"题库媒体不存在: {relative.as_posix()}")
    owner_run_id = relative.parts[0]
    owner_run_dir = get_run_dir(owner_run_id)
    try:
        inside_run = media_path.relative_to(owner_run_dir).as_posix()
    except ValueError as exc:
        raise ValueError("题库媒体不属于有效运行目录") from exc
    return owner_run_id, inside_run


def _media_url(run_id: str, relative_path: str) -> str:
    return f"/api/video-quiz/{run_id}/media/{quote(relative_path, safe='/')}"


def load_quiz(run_id: str) -> dict:
    run_dir = get_run_dir(run_id)
    data = _read_json(run_dir / "quiz.json")
    if not _is_ready(data):
        raise ValueError("题库尚未生成完成")

    clips = []
    for clip in data.get("clips", []):
        clip_run_id, clip_relative = _stored_media_location(run_dir, str(clip.get("clipPath", "")))
        frame_urls = []
        for frame in clip.get("frames", []):
            frame_run_id, frame_relative = _stored_media_location(run_dir, str(frame))
            frame_urls.append(_media_url(frame_run_id, frame_relative))
        clips.append(
            {
                "id": clip.get("id"),
                "sourceVideo": clip.get("sourceVideo"),
                "start": clip.get("start"),
                "end": clip.get("end"),
                "duration": clip.get("duration"),
                "videoUrl": _media_url(clip_run_id, clip_relative),
                "frameUrls": frame_urls,
            }
        )

    return {
        "id": run_id,
        "title": data.get("title") or "未命名视频题库",
        "topic": data.get("request", {}).get("topic") or "视频观察",
        "generatedAt": data.get("generatedAt"),
        "clips": clips,
        "questions": data.get("questions", []),
    }
