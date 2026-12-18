"""Prompt image derivatives: compressed previews and small WebP thumbnails."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError

from config import PROMPT_COMPRESSED_IMAGES_DIR, PROMPT_THUMBNAILS_DIR
from services.storage import safe_join, validate_id


COVER_SIZE = (256, 256)
GALLERY_MAX_SIZE = (640, 640)
COMPRESSED_QUALITY = 80
COVER_QUALITY = 72
GALLERY_QUALITY = 76


def _webp_name(filename: str) -> str:
    name = str(filename or "").strip()
    if not name or name in {".", ".."} or Path(name).name != name:
        raise ValueError("非法文件名")
    return f"{Path(name).stem}.webp"


def compressed_cover_path(prompt_id: str) -> Path:
    return safe_join(PROMPT_COMPRESSED_IMAGES_DIR, f"{validate_id(prompt_id, 'Prompt ID')}.webp")


def compressed_gallery_path(prompt_id: str, filename: str) -> Path:
    return safe_join(
        PROMPT_COMPRESSED_IMAGES_DIR,
        validate_id(prompt_id, "Prompt ID"),
        _webp_name(filename),
    )


def cover_thumbnail_path(prompt_id: str) -> Path:
    return safe_join(
        PROMPT_THUMBNAILS_DIR,
        "covers",
        f"{validate_id(prompt_id, 'Prompt ID')}.webp",
    )


def gallery_thumbnail_path(prompt_id: str, filename: str) -> Path:
    return safe_join(
        PROMPT_THUMBNAILS_DIR,
        "gallery",
        validate_id(prompt_id, "Prompt ID"),
        _webp_name(filename),
    )


def _is_fresh(target: Path, source: Path) -> bool:
    try:
        return target.is_file() and target.stat().st_mtime_ns >= source.stat().st_mtime_ns
    except OSError:
        return False


def _prepare_mode(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
        return image.convert("RGBA")
    return image.convert("RGB")


def _atomic_save_webp(image: Image.Image, target: Path, quality: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.stem}.{os.getpid()}.{uuid4().hex}.tmp.webp")
    try:
        image.save(temporary, "WEBP", quality=quality, method=6)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def generate_compressed(source: Path, target: Path, force: bool = False) -> bool:
    """Create a full-resolution WebP preview without modifying the original."""
    if not force and _is_fresh(target, source):
        return False
    try:
        with source.open("rb") as source_file:
            with Image.open(source_file) as opened:
                opened.load()
                image = _prepare_mode(ImageOps.exif_transpose(opened))
                _atomic_save_webp(image, target, COMPRESSED_QUALITY)
        return True
    except (OSError, ValueError, UnidentifiedImageError):
        return False


def generate_thumbnail(
    source: Path,
    target: Path,
    *,
    cover: bool,
    force: bool = False,
) -> bool:
    """Create a cropped cover or aspect-preserving gallery thumbnail."""
    if not force and _is_fresh(target, source):
        return False
    try:
        with source.open("rb") as source_file:
            with Image.open(source_file) as opened:
                opened.load()
                oriented = ImageOps.exif_transpose(opened)
                if cover:
                    resized = ImageOps.fit(oriented, COVER_SIZE, method=Image.Resampling.LANCZOS)
                    quality = COVER_QUALITY
                else:
                    resized = oriented.copy()
                    resized.thumbnail(GALLERY_MAX_SIZE, Image.Resampling.LANCZOS, reducing_gap=3.0)
                    quality = GALLERY_QUALITY
                image = _prepare_mode(resized)
                _atomic_save_webp(image, target, quality)
        return True
    except (OSError, ValueError, UnidentifiedImageError):
        return False


def ensure_cover_derivatives(prompt_id: str, original: Path, force: bool = False) -> Path | None:
    compressed = compressed_cover_path(prompt_id)
    generate_compressed(original, compressed, force=force)
    source = compressed if compressed.is_file() else original
    thumbnail = cover_thumbnail_path(prompt_id)
    generate_thumbnail(source, thumbnail, cover=True, force=force)
    return thumbnail if thumbnail.is_file() else None


def ensure_gallery_derivatives(
    prompt_id: str,
    filename: str,
    original: Path,
    force: bool = False,
) -> Path | None:
    compressed = compressed_gallery_path(prompt_id, filename)
    generate_compressed(original, compressed, force=force)
    source = compressed if compressed.is_file() else original
    thumbnail = gallery_thumbnail_path(prompt_id, filename)
    generate_thumbnail(source, thumbnail, cover=False, force=force)
    return thumbnail if thumbnail.is_file() else None


def delete_cover_derivatives(prompt_id: str) -> None:
    for path in (compressed_cover_path(prompt_id), cover_thumbnail_path(prompt_id)):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def delete_gallery_derivatives(prompt_id: str, filename: str) -> None:
    for path in (
        compressed_gallery_path(prompt_id, filename),
        gallery_thumbnail_path(prompt_id, filename),
    ):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
