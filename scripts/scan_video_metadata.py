"""批量读取本地视频元数据，并合并写入 data/videos.json。

默认增量扫描：文件大小和修改时间未变化时复用已有结果。使用 --force 可重新
分析全部视频。脚本依赖 ffprobe（随 FFmpeg 一同安装）。
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = PROJECT_ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from config import VIDEO_DIR, VIDEO_EXTENSIONS, VIDEO_INFO_FILE  # noqa: E402
from services.storage import path_lock, read_json_file, write_json_file  # noqa: E402
from services.video import extract_author, extract_title  # noqa: E402
from services.video_probe import cache_is_current, file_fingerprint, probe_video  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="使用 ffprobe 批量读取视频分辨率、方向、时长、编码等信息。"
    )
    parser.add_argument("--video-dir", type=Path, default=VIDEO_DIR, help="视频目录。")
    parser.add_argument("--output", type=Path, default=VIDEO_INFO_FILE, help="输出 JSON。")
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, max(1, os.cpu_count() or 1)),
        help="并行 ffprobe 数量，默认最多 8。",
    )
    parser.add_argument("--timeout", type=int, default=45, help="单个视频的超时秒数。")
    parser.add_argument("--force", action="store_true", help="忽略缓存，重新扫描全部视频。")
    parser.add_argument("--dry-run", action="store_true", help="只分析并输出汇总，不写入 JSON。")
    return parser


def read_existing(output_path: Path) -> dict[str, Any]:
    data = read_json_file(output_path, {"videos": []})
    return data if isinstance(data, dict) else {"videos": []}


def scan(args: argparse.Namespace) -> tuple[dict[str, dict[str, Any]], int, int]:
    video_dir = args.video_dir.resolve()
    if not video_dir.is_dir():
        raise FileNotFoundError(f"视频目录不存在：{video_dir}")
    if shutil.which("ffprobe") is None:
        raise RuntimeError("未找到 ffprobe，请安装 FFmpeg 并将其加入 PATH")
    if args.workers <= 0 or args.timeout <= 0:
        raise ValueError("--workers 和 --timeout 必须大于 0")

    video_paths = sorted(
        (
            path
            for path in video_dir.iterdir()
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
        ),
        key=lambda path: path.name.casefold(),
    )
    existing_data = read_existing(args.output.resolve())
    existing_map = {
        item.get("fileName"): item
        for item in existing_data.get("videos", [])
        if isinstance(item, dict) and item.get("fileName")
    }

    metadata: dict[str, dict[str, Any]] = {}
    pending: list[tuple[Path, dict[str, Any]]] = []
    cached = 0
    for path in video_paths:
        fingerprint = file_fingerprint(path)
        existing = existing_map.get(path.name, {})
        if not args.force and cache_is_current(existing, fingerprint):
            metadata[path.name] = {
                key: value
                for key, value in existing.items()
                if key not in {"fileName", "author", "title", "path", "playCount", "watchDuration", "lastPlayed", "addedAt"}
            }
            cached += 1
        else:
            pending.append((path, fingerprint))

    print(f"发现 {len(video_paths)} 个视频：待扫描 {len(pending)}，复用缓存 {cached}")
    completed = 0
    errors = 0
    with ThreadPoolExecutor(max_workers=min(args.workers, max(1, len(pending)))) as executor:
        futures = {
            executor.submit(probe_video, path, args.timeout): (path, fingerprint)
            for path, fingerprint in pending
        }
        for future in as_completed(futures):
            path, fingerprint = futures[future]
            completed += 1
            try:
                item = future.result()
            except Exception as exc:  # 单个损坏文件不应中断整个批次
                errors += 1
                item = {
                    "probeStatus": "error",
                    "orientation": "unknown",
                    "orientationLabel": "未知",
                    "metadataError": str(exc)[:500],
                }
                print(f"[失败] {path.name}: {exc}", file=sys.stderr)
            metadata[path.name] = {
                **item,
                **fingerprint,
                "metadataScannedAt": datetime.now(timezone.utc).isoformat(),
            }
            if completed % 10 == 0 or completed == len(pending):
                print(f"进度 {completed}/{len(pending)}，失败 {errors}")
    return metadata, cached, errors


def merge_and_write(args: argparse.Namespace, metadata: dict[str, dict[str, Any]]) -> dict[str, Any]:
    output_path = args.output.resolve()
    now = datetime.now().isoformat()
    with path_lock(output_path):
        existing_data = read_existing(output_path)
        existing_map = {
            item.get("fileName"): item
            for item in existing_data.get("videos", [])
            if isinstance(item, dict) and item.get("fileName")
        }
        videos = []
        for file_name in sorted(metadata, key=str.casefold):
            existing = existing_map.get(file_name, {})
            videos.append(
                {
                    **existing,
                    "fileName": file_name,
                    "author": extract_author(file_name),
                    "title": extract_title(file_name),
                    "path": f"/api/video/file/{file_name}",
                    "playCount": int(existing.get("playCount", 0)),
                    "watchDuration": int(existing.get("watchDuration", 0)),
                    "lastPlayed": existing.get("lastPlayed"),
                    "addedAt": existing.get("addedAt", now),
                    **metadata[file_name],
                }
            )

        videos.extend(
            item
            for item in existing_data.get("videos", [])
            if isinstance(item, dict)
            and item.get("sourceType") == "network"
            and item.get("url")
        )

        counts = {"landscape": 0, "portrait": 0, "square": 0, "unknown": 0}
        for video in videos:
            orientation = video.get("orientation", "unknown")
            counts[orientation if orientation in counts else "unknown"] += 1
        result = {
            **existing_data,
            "success": True,
            "videos": videos,
            "updatedAt": now,
            "metadataUpdatedAt": now,
            "totalVideos": len(videos),
            "totalAuthors": len({item["author"] for item in videos}),
            "orientationCounts": counts,
            "metadataErrors": sum(item.get("probeStatus") == "error" for item in videos),
        }
        if not args.dry_run:
            write_json_file(output_path, result)
        return result


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()
    metadata, cached, errors = scan(args)
    result = merge_and_write(args, metadata)
    counts = result["orientationCounts"]
    print(
        "扫描完成："
        f"横屏 {counts['landscape']}，竖屏 {counts['portrait']}，"
        f"方形 {counts['square']}，未知 {counts['unknown']}；"
        f"缓存 {cached}，失败 {errors}"
    )
    print("未写入文件（dry-run）" if args.dry_run else f"已更新：{args.output.resolve()}")
    return 0 if errors == 0 else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        raise SystemExit(1)
