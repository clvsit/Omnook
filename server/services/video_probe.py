"""ffprobe parsing shared by the metadata script and video upload."""

from __future__ import annotations

import json
import math
import subprocess
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Any


def parse_number(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


def parse_rate(value: Any) -> float:
    if not value or value in {"0/0", "N/A"}:
        return 0.0
    try:
        rate = float(Fraction(str(value)))
        return round(rate, 3) if math.isfinite(rate) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def parse_rotation(stream: dict[str, Any]) -> int:
    values: list[Any] = [stream.get("tags", {}).get("rotate")]
    values.extend(item.get("rotation") for item in stream.get("side_data_list", []))
    for value in values:
        if value is None:
            continue
        try:
            rotation = int(round(float(value))) % 360
            return rotation - 360 if rotation > 180 else rotation
        except (TypeError, ValueError):
            continue
    return 0


def classify_orientation(width: int, height: int) -> tuple[str, str, float]:
    if width <= 0 or height <= 0:
        return "unknown", "未知", 0.0
    ratio = width / height
    if ratio > 1.1:
        return "landscape", "横屏", round(ratio, 4)
    if ratio < 0.9:
        return "portrait", "竖屏", round(ratio, 4)
    return "square", "方形", round(ratio, 4)


def probe_video(video_path: Path, timeout: int = 45) -> dict[str, Any]:
    """Read one local file with ffprobe. Raises RuntimeError when no video stream is confirmed."""
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ffprobe 超过 {timeout} 秒") from exc
    if result.returncode != 0:
        detail = (result.stderr or "ffprobe 执行失败").strip().splitlines()[-1]
        raise RuntimeError(detail[:500])
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ffprobe 返回了无效 JSON") from exc

    streams = payload.get("streams", [])
    video_stream = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio_stream = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if not video_stream:
        raise RuntimeError("文件中没有视频流")

    width = int(parse_number(video_stream.get("width")))
    height = int(parse_number(video_stream.get("height")))
    rotation = parse_rotation(video_stream)
    display_width, display_height = width, height
    if abs(rotation) % 180 == 90:
        display_width, display_height = height, width
    orientation, orientation_label, aspect_ratio = classify_orientation(display_width, display_height)

    format_info = payload.get("format", {})
    duration = parse_number(format_info.get("duration")) or parse_number(video_stream.get("duration"))
    bit_rate = int(parse_number(format_info.get("bit_rate")) or parse_number(video_stream.get("bit_rate")))
    frame_rate = parse_rate(video_stream.get("avg_frame_rate")) or parse_rate(video_stream.get("r_frame_rate"))

    return {
        "probeStatus": "ok",
        "width": width,
        "height": height,
        "displayWidth": display_width,
        "displayHeight": display_height,
        "aspectRatio": aspect_ratio,
        "displayAspectRatio": video_stream.get("display_aspect_ratio") or None,
        "orientation": orientation,
        "orientationLabel": orientation_label,
        "rotation": rotation,
        "duration": round(duration, 3),
        "frameRate": frame_rate,
        "videoCodec": video_stream.get("codec_name") or None,
        "pixelFormat": video_stream.get("pix_fmt") or None,
        "bitRate": bit_rate,
        "formatName": format_info.get("format_name") or None,
        "hasAudio": audio_stream is not None,
        "audioCodec": audio_stream.get("codec_name") if audio_stream else None,
        "audioChannels": int(parse_number(audio_stream.get("channels"))) if audio_stream else 0,
        "audioSampleRate": int(parse_number(audio_stream.get("sample_rate"))) if audio_stream else 0,
    }


def file_fingerprint(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {
        "fileSize": stat.st_size,
        "modifiedTimeNs": stat.st_mtime_ns,
        "modifiedAt": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
    }


def cache_is_current(existing: dict[str, Any], fingerprint: dict[str, Any]) -> bool:
    return (
        existing.get("probeStatus") == "ok"
        and existing.get("fileSize") == fingerprint["fileSize"]
        and existing.get("modifiedTimeNs") == fingerprint["modifiedTimeNs"]
    )
