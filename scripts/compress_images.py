"""把图片压缩到新目录，并保留相对路径。

依赖 Pillow。默认长边超过 2048 像素时等比缩小，JPEG / WebP 按质量重编码，
PNG / GIF / BMP 做优化重编码。重编码没有变小、且尺寸也没变时，原样复制，
避免无收益的质量损失。动图和 SVG 原样复制。已有且不旧于源文件的结果会跳过，
调整质量或长边后用 --force 重跑。

照片类 PNG 用无损格式时体积下降有限。--format webp 会把静态图转成有损 WebP，
完全不透明的图会去掉透明通道。
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = PROJECT_ROOT / "data" / "images"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "images-compressed"

RASTER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
COPY_EXTENSIONS = {".svg"}
IMAGE_EXTENSIONS = RASTER_EXTENSIONS | COPY_EXTENSIONS

try:
    from PIL import Image, ImageOps, UnidentifiedImageError
except ImportError:  # 在参数解析前失败，避免扫完目录才发现缺依赖
    print("需要 Pillow：pip install Pillow", file=sys.stderr)
    raise SystemExit(1)


@dataclass(frozen=True)
class CompressResult:
    relative_path: str
    status: str
    source_bytes: int
    output_bytes: int
    detail: str = ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="压缩 data/images 下的图片到新目录，保留文件夹结构。"
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="图片根目录。")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="压缩结果目录，默认 data/images-compressed。",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=82,
        help="JPEG 和 WebP 的质量，1–100，默认 82。--format keep 时 PNG 仍是无损优化。",
    )
    parser.add_argument(
        "--format",
        choices=("keep", "webp"),
        default="keep",
        help="keep 保留原后缀；webp 把静态图转成有损 WebP，压缩率更高。",
    )
    parser.add_argument(
        "--max-edge",
        type=int,
        default=2048,
        help="长边上限（像素）。超出则等比缩小。0 表示不缩放，默认 2048。",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=min(4, max(1, os.cpu_count() or 1)),
        help="并行数量，默认最多 4。",
    )
    parser.add_argument("--force", action="store_true", help="忽略已有结果，全部重新压缩。")
    parser.add_argument("--dry-run", action="store_true", help="只统计可节省的体积，不写文件。")
    return parser


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def ensure_dirs(source: Path, output: Path) -> tuple[Path, Path]:
    source = source.resolve()
    output = output.resolve()
    if not source.is_dir():
        raise FileNotFoundError(f"图片目录不存在：{source}")
    if output == source or source in output.parents or output in source.parents:
        raise ValueError(f"输出目录不能位于源目录内部，也不能反过来：{output}")
    if source.suffix.lower() in IMAGE_EXTENSIONS:
        raise ValueError(f"源路径应是目录：{source}")
    return source, output


def collect_images(source: Path) -> list[Path]:
    files = [
        path
        for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    ]
    return sorted(files, key=lambda path: path.relative_to(source).as_posix().casefold())


def flatten_rgb(image: Image.Image) -> Image.Image:
    if image.mode == "RGB":
        return image
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def limit_edge(image: Image.Image, max_edge: int) -> tuple[Image.Image, bool]:
    image = ImageOps.exif_transpose(image)
    if max_edge <= 0 or max(image.size) <= max_edge:
        return image, False
    resized = image.copy()
    resample = getattr(Image, "Resampling", Image).LANCZOS
    resized.thumbnail((max_edge, max_edge), resample)
    return resized, True


def has_transparency(image: Image.Image) -> bool:
    if image.mode in {"RGBA", "LA"}:
        return image.getchannel("A").getextrema() != (255, 255)
    return image.mode == "P" and "transparency" in image.info


def encode_webp(image: Image.Image, quality: int) -> bytes:
    prepared = image.convert("RGBA") if has_transparency(image) else flatten_rgb(image)
    buffer = BytesIO()
    prepared.save(buffer, format="WEBP", quality=quality, method=6)
    return buffer.getvalue()


def encode_raster(image: Image.Image, suffix: str, quality: int) -> bytes:
    buffer = BytesIO()
    if suffix in {".jpg", ".jpeg"}:
        flatten_rgb(image).save(
            buffer,
            format="JPEG",
            quality=quality,
            optimize=True,
            progressive=True,
        )
    elif suffix == ".webp":
        prepared = image.convert("RGBA") if "A" in image.getbands() else image.convert("RGB")
        prepared.save(buffer, format="WEBP", quality=quality, method=6)
    elif suffix == ".png":
        image.save(buffer, format="PNG", optimize=True, compress_level=9)
    elif suffix == ".gif":
        image.save(buffer, format="GIF", optimize=True)
    elif suffix == ".bmp":
        image.save(buffer, format="BMP")
    else:
        raise ValueError(f"不支持的图片格式：{suffix}")
    return buffer.getvalue()


def write_bytes(destination: Path, payload: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    try:
        temporary.write_bytes(payload)
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def compress_one(
    source_root: Path,
    output_root: Path,
    path: Path,
    *,
    quality: int,
    max_edge: int,
    image_format: str,
    force: bool,
    dry_run: bool,
) -> CompressResult:
    relative = path.relative_to(source_root)
    source_bytes = path.stat().st_size
    suffix = path.suffix.lower()
    convert_webp = image_format == "webp" and suffix in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
    destination = output_root / (relative.with_suffix(".webp") if convert_webp else relative)

    if (
        not force
        and destination.is_file()
        and destination.stat().st_mtime >= path.stat().st_mtime
    ):
        return CompressResult(
            destination.relative_to(output_root).as_posix(),
            "skipped",
            source_bytes,
            destination.stat().st_size,
        )

    if suffix in COPY_EXTENSIONS:
        payload = path.read_bytes()
        if not dry_run:
            write_bytes(destination, payload)
        return CompressResult(relative.as_posix(), "copied", source_bytes, len(payload), "矢量图")

    with Image.open(path) as image:
        if getattr(image, "n_frames", 1) > 1:
            payload = path.read_bytes()
            if not dry_run:
                write_bytes(output_root / relative, payload)
            return CompressResult(relative.as_posix(), "copied", source_bytes, len(payload), "动图")
        prepared, resized = limit_edge(image, max_edge)
        if image_format == "webp":
            encoded = encode_webp(prepared, quality)
            destination = output_root / relative.with_suffix(".webp")
            convert_webp = True
        else:
            encoded = encode_raster(prepared, suffix, quality)

    # 尺寸没变且体积没有下降时保留原字节，重编码只会损失质量。
    # 转成 WebP 时仍写出新格式，否则照片 PNG 会一直停在无损体积。
    if convert_webp or resized or len(encoded) < source_bytes:
        payload = encoded
        status = "compressed"
        if convert_webp and resized:
            detail = "WebP，已缩小"
        elif convert_webp:
            detail = "WebP"
        elif resized:
            detail = "已缩小"
        else:
            detail = ""
    else:
        payload = path.read_bytes()
        destination = output_root / relative
        status = "copied"
        detail = "重编码未变小"

    if not dry_run:
        legacy = output_root / relative
        if legacy != destination and legacy.is_file():
            legacy.unlink()
        write_bytes(destination, payload)
    return CompressResult(
        destination.relative_to(output_root).as_posix(),
        status,
        source_bytes,
        len(payload),
        detail,
    )


def validate_args(args: argparse.Namespace) -> None:
    if not 1 <= args.quality <= 100:
        raise ValueError("--quality 必须在 1 到 100 之间")
    if args.max_edge < 0:
        raise ValueError("--max-edge 不能为负数，0 表示不缩放")
    if args.workers < 1:
        raise ValueError("--workers 必须是正整数")
    if args.format not in {"keep", "webp"}:
        raise ValueError("--format 只能是 keep 或 webp")


def run(args: argparse.Namespace) -> list[CompressResult]:
    validate_args(args)
    source, output = ensure_dirs(args.source, args.output)
    files = collect_images(source)
    if not files:
        print(f"没有找到图片：{source}")
        return []

    print(f"源目录：{source}")
    print(f"输出目录：{output}")
    print(
        f"共 {len(files)} 张，格式 {args.format}，质量 {args.quality}，"
        f"长边上限 {'不限制' if args.max_edge == 0 else args.max_edge}，"
        f"并行 {args.workers}"
    )

    results: list[CompressResult] = []
    print_lock = threading.Lock()
    completed = 0

    def record(result: CompressResult) -> None:
        nonlocal completed
        with print_lock:
            completed += 1
            label = {
                "compressed": "压缩",
                "copied": "复制",
                "skipped": "跳过",
                "failed": "失败",
            }[result.status]
            extra = f"（{result.detail}）" if result.detail else ""
            print(
                f"[{completed}/{len(files)}] {label}{extra} {result.relative_path}  "
                f"{format_bytes(result.source_bytes)} -> {format_bytes(result.output_bytes)}",
                flush=True,
            )

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                compress_one,
                source,
                output,
                path,
                quality=args.quality,
                max_edge=args.max_edge,
                image_format=args.format,
                force=args.force,
                dry_run=args.dry_run,
            ): path
            for path in files
        }
        for future in as_completed(futures):
            path = futures[future]
            try:
                result = future.result()
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                result = CompressResult(
                    path.relative_to(source).as_posix(),
                    "failed",
                    path.stat().st_size if path.exists() else 0,
                    0,
                    str(exc),
                )
            results.append(result)
            record(result)
    return results


def print_summary(results: list[CompressResult], dry_run: bool) -> int:
    if not results:
        return 0
    counts = {"compressed": 0, "copied": 0, "skipped": 0, "failed": 0}
    source_bytes = 0
    output_bytes = 0
    for item in results:
        counts[item.status] += 1
        source_bytes += item.source_bytes
        output_bytes += item.output_bytes
    saved = source_bytes - output_bytes
    ratio = (saved / source_bytes * 100) if source_bytes else 0
    print(
        "完成："
        f"压缩 {counts['compressed']}，复制 {counts['copied']}，"
        f"跳过 {counts['skipped']}，失败 {counts['failed']}；"
        f"{format_bytes(source_bytes)} -> {format_bytes(output_bytes)}，"
        f"减少 {format_bytes(saved)}（{ratio:.1f}%）"
    )
    if dry_run:
        print("未写入文件（dry-run）")
    return 0 if counts["failed"] == 0 else 2


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()
    results = run(args)
    return print_summary(results, args.dry_run)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        raise SystemExit(1)
