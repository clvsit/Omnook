import os
import subprocess
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import video_thumbnail as covers
from services import video


class VideoThumbnailTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        for module, name, value in (
            (covers, "VIDEO_DIR", self.root),
            (covers, "CACHE_DIR", self.root / "covers"),
            (video, "VIDEO_DIR", self.root),
            (video, "VIDEO_INFO_FILE", self.root / "info.json"),
        ):
            patcher = patch.object(module, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        (self.root / "video.mp4").write_bytes(b"source")

    @staticmethod
    def render_cover(command, **kwargs):
        Path(command[-1]).write_bytes(b"jpeg")
        return subprocess.CompletedProcess(command, 0)

    def create_cover(self, file_name="video.mp4"):
        with patch.object(covers.subprocess, "run", side_effect=self.render_cover):
            return covers.thumbnail_path(file_name)

    def test_cache_reused_and_source_changes_invalidate(self):
        def render(command, **kwargs):
            Path(command[-1]).write_bytes(b"jpeg")
            return subprocess.CompletedProcess(command, 0)
        with patch.object(covers.subprocess, "run", side_effect=render) as run:
            first = covers.thumbnail_path("video.mp4")
            self.assertEqual(covers.thumbnail_path("video.mp4"), first)
            self.assertEqual(run.call_count, 1)
            (self.root / "video.mp4").write_bytes(b"changed source")
            self.assertNotEqual(covers.thumbnail_path("video.mp4"), first)
            self.assertEqual(run.call_count, 2)

    def test_short_clip_retries_first_frame(self):
        def render(command, **kwargs):
            if command[command.index("-ss") + 1] == "0":
                Path(command[-1]).write_bytes(b"jpeg")
            return subprocess.CompletedProcess(command, 0)
        with patch.object(covers.subprocess, "run", side_effect=render) as run:
            self.assertTrue(covers.thumbnail_path("video.mp4").exists())
            self.assertEqual(run.call_count, 2)

    def test_failure_cooldown_and_temporary_cleanup(self):
        with patch.object(covers.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 20)) as run:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    covers.thumbnail_path("video.mp4")
            self.assertEqual(run.call_count, 1)
            self.assertEqual(list((self.root / "covers").glob("*.jpg")), [])

    def test_missing_and_unsafe_paths(self):
        with self.assertRaises(FileNotFoundError):
            covers.thumbnail_path("missing.mp4")
        with self.assertRaises(ValueError):
            covers.thumbnail_path("../outside.mp4")

    def test_saved_network_video(self):
        data = {"videos": [{"fileName": "network:123", "sourceType": "network", "url": "https://example.com/video.mp4"}]}
        def render(command, **kwargs):
            self.assertIn("https://example.com/video.mp4", command)
            self.assertIn("-rw_timeout", command)
            Path(command[-1]).write_bytes(b"jpeg")
            return subprocess.CompletedProcess(command, 0)
        with patch.object(covers, "read_video_info", return_value=data), patch.object(covers.subprocess, "run", side_effect=render):
            self.assertTrue(covers.thumbnail_path("network:123").exists())
            with self.assertRaises(FileNotFoundError):
                covers.thumbnail_path("network:unknown")

    def test_cleanup_deleted_and_replaced_sources_preserves_current_covers(self):
        original = self.create_cover()
        (self.root / "video.mp4").write_bytes(b"new source")
        replacement = self.create_cover()
        deleted_source = self.root / "deleted.mp4"
        deleted_source.write_bytes(b"source")
        deleted_cover = self.create_cover(deleted_source.name)
        deleted_source.unlink()

        self.assertEqual(covers.cleanup_thumbnail_cache(), 2)
        self.assertFalse(original.exists())
        self.assertFalse(deleted_cover.exists())
        self.assertEqual(replacement.read_bytes(), b"jpeg")
        self.assertEqual((self.root / "video.mp4").read_bytes(), b"new source")
        self.assertEqual(covers.cleanup_thumbnail_cache(), 0)

    def test_failure_expiry_and_explicit_retry(self):
        with patch.object(covers.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 20)):
            with self.assertRaises(RuntimeError):
                covers.thumbnail_path("video.mp4")
        failure = next(covers.CACHE_DIR.glob("*.failed"))
        self.assertEqual(covers.cleanup_thumbnail_cache(), 0)
        past = time.time() - 301
        os.utime(failure, (past, past))
        self.assertEqual(covers.cleanup_thumbnail_cache(), 1)
        failure.touch()
        self.assertEqual(covers.cleanup_thumbnail_cache(retry_failed=True), 1)
        self.assertTrue(self.create_cover().exists())

    def test_cleanup_removes_only_owned_and_old_temporary_files(self):
        cover = self.create_cover()
        abandoned = covers.CACHE_DIR / f"{'0' * 64}.{'1' * 32}.jpg"
        active = covers.CACHE_DIR / f"{'0' * 64}.{'2' * 32}.jpg"
        unrelated = covers.CACHE_DIR / "personal.jpg"
        nested = covers.CACHE_DIR / f"{'3' * 64}.jpg"
        for path in (abandoned, active, unrelated):
            path.write_bytes(b"keep unless stale temporary")
        nested.mkdir()
        past = time.time() - 3601
        os.utime(abandoned, (past, past))

        self.assertEqual(covers.cleanup_thumbnail_cache(), 1)
        self.assertFalse(abandoned.exists())
        for path in (cover, active, unrelated, nested):
            self.assertTrue(path.exists())

    def test_unavailable_source_directory_preserves_cache(self):
        cover = self.create_cover()
        with patch.object(covers, "VIDEO_DIR", self.root / "unavailable"):
            with self.assertLogs(covers.__name__, level="WARNING"):
                self.assertEqual(covers.cleanup_thumbnail_cache(), 0)
        self.assertTrue(cover.exists())

    def test_cleanup_does_not_interrupt_running_generation(self):
        def render(command, **kwargs):
            self.render_cover(command)
            self.assertEqual(covers.cleanup_thumbnail_cache(), 0)
            self.assertTrue(Path(command[-1]).exists())
            return subprocess.CompletedProcess(command, 0)
        with patch.object(covers.subprocess, "run", side_effect=render):
            self.assertTrue(covers.thumbnail_path("video.mp4").exists())

    def test_deleted_source_is_not_republished_by_running_generation(self):
        def render(command, **kwargs):
            self.render_cover(command)
            (self.root / "video.mp4").unlink()
            covers.cleanup_thumbnail_cache()
            return subprocess.CompletedProcess(command, 0)
        with patch.object(covers.subprocess, "run", side_effect=render):
            with self.assertRaises(RuntimeError):
                covers.thumbnail_path("video.mp4")
        self.assertEqual(list(covers.CACHE_DIR.iterdir()), [])

    def client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.video import router

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        self.addCleanup(client.close)
        return client

    def test_scan_cleans_old_covers_and_resets_failures(self):
        original = self.create_cover()
        (self.root / "video.mp4").write_bytes(b"new source")
        with patch.object(covers.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 20)):
            with self.assertRaises(RuntimeError):
                covers.thumbnail_path("video.mp4")
        response = self.client().post("/api/video/scan")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])
        self.assertFalse(original.exists())
        self.assertEqual(list(covers.CACHE_DIR.iterdir()), [])
        self.assertTrue(self.create_cover().exists())

    def test_network_delete_cleans_its_cover_and_preserves_local_cover(self):
        local_cover = self.create_cover()
        item = video.add_network_video("https://example.com/video.mp4")
        network_cover = self.create_cover(item["fileName"])
        # A saved network cover remains valid across scans.
        self.assertEqual(covers.cleanup_thumbnail_cache(), 0)
        response = self.client().delete(f"/api/video/network/{item['fileName']}")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(network_cover.exists())
        self.assertTrue(local_cover.exists())

    def test_failed_scan_never_cleans_cache(self):
        cover = self.create_cover()
        with patch.object(video, "scan_and_update", side_effect=OSError("unavailable")):
            with patch.object(covers, "cleanup_thumbnail_cache") as cleanup:
                self.assertEqual(self.client().post("/api/video/scan").status_code, 500)
                cleanup.assert_not_called()
        self.assertTrue(cover.exists())

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg unavailable")
    def test_real_short_video_cover(self):
        from PIL import Image

        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "color=c=red:s=640x360:d=0.5",
                        "-c:v", "mpeg4", str(self.root / "video.mp4")],
                       check=True, capture_output=True, timeout=20)
        cover = covers.thumbnail_path("video.mp4")
        with Image.open(cover) as image:
            self.assertEqual(image.size, (320, 180))
            self.assertGreater(image.getpixel((100, 100))[0], 200)


if __name__ == "__main__":
    unittest.main()
