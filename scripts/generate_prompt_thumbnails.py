"""Batch-generate Prompt thumbnails from data/prompts-compressed.

Usage:
    python scripts/generate_prompt_thumbnails.py
    python scripts/generate_prompt_thumbnails.py --workers 4 --force
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = PROJECT_ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from config import PROMPT_COMPRESSED_IMAGES_DIR, PROMPT_THUMBNAILS_DIR
from services.prompt_thumbnails import generate_thumbnail


def thumbnail_target(source: Path) -> tuple[Path, bool]:
    relative = source.relative_to(PROMPT_COMPRESSED_IMAGES_DIR)
    if len(relative.parts) == 1:
        return PROMPT_THUMBNAILS_DIR / "covers" / source.name, True
    return PROMPT_THUMBNAILS_DIR / "gallery" / relative, False


def process_one(source: Path, force: bool) -> tuple[str, int, int]:
    target, is_cover = thumbnail_target(source)
    generated = generate_thumbnail(source, target, cover=is_cover, force=force)
    if not target.is_file():
        return "failed", source.stat().st_size, 0
    return ("generated" if generated else "skipped"), source.stat().st_size, target.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate cached WebP thumbnails for Prompt images.")
    parser.add_argument("--workers", type=int, default=4, help="Parallel workers (default: 4)")
    parser.add_argument("--force", action="store_true", help="Regenerate existing thumbnails")
    args = parser.parse_args()

    sources = sorted(PROMPT_COMPRESSED_IMAGES_DIR.rglob("*.webp"))
    if not sources:
        print(f"No WebP files found under {PROMPT_COMPRESSED_IMAGES_DIR}")
        return 1

    counts = {"generated": 0, "skipped": 0, "failed": 0}
    source_bytes = 0
    thumbnail_bytes = 0
    workers = max(1, min(args.workers, 8))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(process_one, source, args.force): source for source in sources}
        for index, future in enumerate(as_completed(futures), 1):
            source = futures[future]
            try:
                status, input_size, output_size = future.result()
            except Exception as exc:  # keep a large batch resumable
                status, input_size, output_size = "failed", 0, 0
                print(f"FAILED {source}: {exc}")
            counts[status] += 1
            source_bytes += input_size
            thumbnail_bytes += output_size
            if index % 100 == 0 or index == len(sources):
                print(
                    f"[{index}/{len(sources)}] generated={counts['generated']} "
                    f"skipped={counts['skipped']} failed={counts['failed']}"
                )

    print(
        f"Done: {thumbnail_bytes / 1024 / 1024:.1f} MB thumbnails from "
        f"{source_bytes / 1024 / 1024:.1f} MB compressed previews."
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
