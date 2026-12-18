import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image
from services import bookmark


class BookmarkThumbnailTests(unittest.TestCase):
    def test_thumbnail_cache_replacement_and_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(bookmark, "BOOKMARK_IMAGES_DIR", Path(directory)):
                def upload(color):
                    content = BytesIO()
                    Image.new("RGB", (1800, 1200), color).save(content, "PNG")
                    bookmark.upload_bookmark_image("example", ".png", content.getvalue())

                upload("red")
                thumbnail = bookmark.bookmark_thumbnail_path("example")
                with thumbnail.open("rb") as handle, Image.open(handle) as image:
                    self.assertEqual(image.size, (640, 427))
                    self.assertEqual(image.format, "WEBP")
                stamp = thumbnail.stat().st_mtime_ns
                self.assertEqual(bookmark.bookmark_thumbnail_path("example"), thumbnail)
                self.assertEqual(thumbnail.stat().st_mtime_ns, stamp)
                upload("blue")
                self.assertTrue(thumbnail.exists())
                with bookmark.bookmark_thumbnail_path("example").open("rb") as handle, Image.open(handle) as image:
                    self.assertGreater(image.getpixel((0, 0))[2], 200)
                bookmark.delete_bookmark_image("example")
                self.assertFalse(thumbnail.exists())
                self.assertIsNone(bookmark.bookmark_thumbnail_path("example"))

    def test_unsupported_image_falls_back_to_original(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(bookmark, "BOOKMARK_IMAGES_DIR", Path(directory)):
                bookmark.upload_bookmark_image("example", ".png", b"invalid image")
                self.assertEqual(bookmark.bookmark_thumbnail_path("example"),
                                 bookmark.bookmark_image_path("example"))

    def test_version_and_cache_headers_follow_file_replacement(self):
        from routers.bookmark import get_bookmark_thumbnail
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(bookmark, "BOOKMARK_IMAGES_DIR", root / "images"), patch.object(bookmark, "BOOKMARKS_FILE", root / "state.json"):
                bookmark.write_bookmark_state({"bookmarks": [{"id": "example", "hasImage": True, "imageVersion": "stale"}]})
                bookmark.upload_bookmark_image("example", ".png", b"fallback")
                version = bookmark.read_bookmark_state()["bookmarks"][0]["imageVersion"]
                self.assertNotEqual(version, "stale")
                self.assertIn("immutable", get_bookmark_thumbnail("example", version).headers["cache-control"])
                self.assertEqual(get_bookmark_thumbnail("example", "stale").headers["cache-control"], "private, no-cache")

    def test_lookup_does_not_scan_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "example.png").write_bytes(b"image")
            with patch.object(bookmark, "BOOKMARK_IMAGES_DIR", root), patch.object(Path, "iterdir", side_effect=AssertionError("directory scan")):
                self.assertTrue(bookmark.bookmark_image_path("example").samefile(root / "example.png"))
