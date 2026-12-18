import errno
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import video, video_thumbnail, video_upload
from services import storage


OK_PROBE = {
    "probeStatus": "ok",
    "width": 1920,
    "height": 1080,
    "displayWidth": 1920,
    "displayHeight": 1080,
    "orientation": "landscape",
    "orientationLabel": "横屏",
    "duration": 12.5,
    "videoCodec": "h264",
}


def _probe_ok(path, timeout=45):
    return dict(OK_PROBE)


class VideoUploadTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.root.mkdir(exist_ok=True)
        info = self.root / "videos.json"
        for module, name, value in (
            (video, "VIDEO_DIR", self.root),
            (video, "VIDEO_INFO_FILE", info),
            (video_upload, "VIDEO_DIR", self.root),
            (video_thumbnail, "VIDEO_DIR", self.root),
        ):
            patcher = patch.object(module, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        config = patch("config.VIDEO_DIR", self.root)
        config.start()
        self.addCleanup(config.stop)
        self.probe = patch("services.video_upload.probe_video", side_effect=_probe_ok)
        self.probe.start()
        self.addCleanup(self.probe.stop)

    def client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.video import router

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        self.addCleanup(client.close)
        return client

    def upload(self, name, body, client=None):
        client = client or self.client()
        return client.post("/api/video/upload", files={"file": (name, body, "application/octet-stream")})

    def test_traversal_lands_inside_the_video_root(self):
        response = self.upload("../../secret.mp4", b"secret-bytes")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((self.root / "secret.mp4").read_bytes(), b"secret-bytes")
        self.assertFalse((self.root.parent / "secret.mp4").exists())
        self.assertNotIn("secret.mp4", [path.name for path in self.root.parent.iterdir() if path.is_file()])

    def test_collision_keeps_the_original_bytes_and_play_count(self):
        (self.root / "演示.mp4").write_bytes(b"original")
        video.upsert_local_video("演示.mp4", {"playCount": 4, "probeStatus": "ok"})
        video.update_play_info("演示.mp4", play_count=4)
        response = self.upload("演示.mp4", b"new-bytes")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["video"]["fileName"], "演示 2.mp4")
        self.assertEqual(body["renamed"], {"from": "演示.mp4", "to": "演示 2.mp4"})
        self.assertEqual((self.root / "演示.mp4").read_bytes(), b"original")
        self.assertEqual((self.root / "演示 2.mp4").read_bytes(), b"new-bytes")
        stored = {item["fileName"]: item for item in video.read_video_info()["videos"]}
        self.assertEqual(stored["演示.mp4"]["playCount"], 4)
        self.assertEqual(stored["演示 2.mp4"]["playCount"], 0)

    def test_rejected_files_leave_the_directory_empty(self):
        client = self.client()
        for name, body in (("note.txt", b"text"), ("tool.exe", b"bin"), ("empty.mp4", b"")):
            response = self.upload(name, body, client)
            self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual([path for path in self.root.rglob("*") if path.is_file()], [])

    def test_over_limit_removes_the_partial(self):
        with patch.object(video_upload, "VIDEO_UPLOAD_MAX_BYTES", 8):
            response = self.upload("clip.mp4", b"0123456789")
        self.assertEqual(response.status_code, 400, response.text)
        self.assertIn("文件过大", response.json()["detail"])
        uploads = self.root / ".uploads"
        self.assertFalse(uploads.exists() and any(uploads.iterdir()))

    def test_disk_full_removes_the_partial_and_skips_the_catalog(self):
        def full(handle, chunk, written):
            raise OSError(errno.ENOSPC, "full")

        with patch("services.video_upload._write_chunk", full):
            response = self.upload("clip.mp4", b"0123456789")
        self.assertEqual(response.status_code, 507, response.text)
        self.assertEqual(response.json()["detail"], "磁盘空间不足")
        self.assertFalse((self.root / "videos.json").exists())
        uploads = self.root / ".uploads"
        self.assertFalse(uploads.exists() and any(uploads.iterdir()))

    def test_missing_video_stream_is_not_published(self):
        def no_stream(path, timeout=45):
            raise RuntimeError("文件中没有视频流")

        with patch("services.video_upload.probe_video", no_stream):
            response = self.upload("broken.mp4", b"not-a-video")
        self.assertEqual(response.status_code, 422, response.text)
        self.assertFalse((self.root / "broken.mp4").exists())
        self.assertFalse((self.root / "videos.json").exists())

    def test_probe_fields_and_summary_keep_network_rows(self):
        info = self.root / "videos.json"
        info.write_text(
            '{"videos":[{"fileName":"network:1","sourceType":"network","url":"https://example.com/a.mp4","author":"网络来源","title":"网络"}],"metadataUpdatedAt":"keep-me","updatedAt":"old"}',
            encoding="utf-8",
        )
        response = self.upload("【作者】标题.mp4", b"bytes")
        self.assertEqual(response.status_code, 200, response.text)
        video_row = response.json()["video"]
        self.assertEqual(video_row["author"], "作者")
        self.assertEqual(video_row["title"], "标题")
        self.assertEqual(video_row["duration"], 12.5)
        self.assertEqual(video_row["orientation"], "landscape")
        self.assertIn("fileSize", video_row)
        stored = video.read_video_info()
        names = [item["fileName"] for item in stored["videos"]]
        self.assertEqual(names[0], "network:1")
        self.assertIn("【作者】标题.mp4", names)
        self.assertEqual(stored["metadataUpdatedAt"], "keep-me")
        self.assertEqual(stored["totalVideos"], 2)
        self.assertEqual(stored["metadataErrors"], 0)
        self.assertEqual(stored["orientationCounts"]["landscape"], 1)

    def test_missing_ffprobe_keeps_the_file_with_unknown_label(self):
        with patch("services.video_upload.probe_video", side_effect=FileNotFoundError("ffprobe")):
            response = self.upload("later.mp4", b"bytes")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["video"]["orientationLabel"], "未知")
        self.assertEqual(response.json()["video"]["probeStatus"], "error")
        self.assertTrue((self.root / "later.mp4").is_file())
        self.assertEqual(video.read_video_info()["metadataErrors"], 1)

    def test_uploads_directory_is_not_scanned_or_served(self):
        (self.root / "keep.mp4").write_bytes(b"keep")
        hidden = self.root / ".uploads"
        hidden.mkdir()
        (hidden / "abc.mp4").write_bytes(b"temp")
        (self.root / "notes.txt").write_text("notes", encoding="utf-8")
        names = [item["fileName"] for item in video.scan_and_update()["videos"]]
        self.assertEqual(names, ["keep.mp4"])
        client = self.client()
        self.assertNotEqual(client.get("/api/video/file/.uploads/abc.mp4").status_code, 200)
        self.assertNotEqual(client.get("/api/video/thumbnail/.uploads/abc.mp4").status_code, 200)
        self.assertNotEqual(client.get("/api/video/file/notes.txt").status_code, 200)
        served = client.get("/api/video/file/keep.mp4")
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served.headers["accept-ranges"], "bytes")
        self.assertEqual(served.headers["x-content-type-options"], "nosniff")

    def test_second_upload_is_rejected_before_writing(self):
        video_upload.upload_lock.acquire()
        try:
            response = self.upload("second.mp4", b"bytes")
        finally:
            video_upload.upload_lock.release()
        self.assertEqual(response.status_code, 429, response.text)
        uploads = self.root / ".uploads"
        self.assertFalse(uploads.exists() and any(uploads.iterdir()))

    def test_upload_does_not_construct_a_spooled_file(self):
        class Boom:
            def __init__(self, *args, **kwargs):
                raise AssertionError("spooled")

        with patch("tempfile.SpooledTemporaryFile", Boom), patch("starlette.formparsers.SpooledTemporaryFile", Boom):
            response = self.upload("plain.mp4", b"bytes")
        self.assertEqual(response.status_code, 200, response.text)

    def test_scan_inside_the_lock_keeps_probe_fields(self):
        (self.root / "new.mp4").write_bytes(b"new")
        video.upsert_local_video("new.mp4", {"duration": 12.5, "probeStatus": "ok", "orientation": "landscape"})

        def listing():
            lock = storage._lock_for(video.VIDEO_INFO_FILE)
            if lock._is_owned():
                return ["new.mp4"]
            return []

        with patch.object(video, "list_local_video_names", side_effect=listing):
            result = video.scan_and_update()
        item = next(row for row in result["videos"] if row["fileName"] == "new.mp4")
        self.assertEqual(item["duration"], 12.5)

    def test_blank_details_stay_absent(self):
        response = self.upload("plain.mp4", b"bytes")
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["title"], "plain")
        self.assertEqual(row["author"], "未知")
        self.assertNotIn("dance", row)
        self.assertNotIn("cast", row)
        self.assertNotIn("titleLocked", row)
        scanned = video.scan_and_update()["videos"][0]
        self.assertNotIn("dance", scanned)
        self.assertNotIn("cast", scanned)

    def test_edited_details_survive_scan(self):
        response = self.client().post(
            "/api/video/upload",
            files={"file": ("【作者】标题.mp4", b"bytes", "application/octet-stream")},
            data={"title": "改过的标题", "author": "手填作者", "dance": "花吻", "cast": "group"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["title"], "改过的标题")
        self.assertEqual(row["author"], "手填作者")
        self.assertEqual(row["dance"], "花吻")
        self.assertEqual(row["cast"], "group")
        self.assertTrue(row["titleLocked"])
        self.assertTrue(row["authorLocked"])
        kept = video.scan_and_update()["videos"][0]
        self.assertEqual(kept["title"], "改过的标题")
        self.assertEqual(kept["author"], "手填作者")
        self.assertEqual(kept["dance"], "花吻")
        self.assertEqual(kept["cast"], "group")

    def test_unchanged_title_is_not_locked(self):
        response = self.client().post(
            "/api/video/upload",
            files={"file": ("【作者】标题.mp4", b"bytes", "application/octet-stream")},
            data={"title": "标题", "author": "作者", "dance": "  ", "cast": ""},
        )
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["title"], "标题")
        self.assertEqual(row["author"], "作者")
        self.assertNotIn("titleLocked", row)
        self.assertNotIn("dance", row)
        self.assertNotIn("cast", row)

    def test_invalid_cast_is_not_published(self):
        response = self.client().post(
            "/api/video/upload",
            files={"file": ("clip.mp4", b"bytes", "application/octet-stream")},
            data={"cast": "trio"},
        )
        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(response.json()["detail"], "人数只能是单人或多人")
        self.assertFalse((self.root / "clip.mp4").exists())
        self.assertFalse((self.root / "videos.json").exists())

    def test_edit_details_keeps_the_file_and_play_stats(self):
        (self.root / "【作者】标题.mp4").write_bytes(b"bytes")
        video.upsert_local_video("【作者】标题.mp4", {})
        video.update_play_info(
            "【作者】标题.mp4",
            play_count=7,
            watch_duration=90,
            last_played="2026-01-01T00:00:00",
        )
        response = self.client().put(
            "/api/video/details",
            json={
                "fileName": "【作者】标题.mp4",
                "title": "改过的标题",
                "author": "手填作者",
                "dance": "花吻",
                "cast": "single",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["fileName"], "【作者】标题.mp4")
        self.assertEqual(row["playCount"], 7)
        self.assertEqual(row["watchDuration"], 90)
        self.assertEqual(row["lastPlayed"], "2026-01-01T00:00:00")
        self.assertEqual(row["title"], "改过的标题")
        self.assertEqual(row["dance"], "花吻")
        self.assertEqual((self.root / "【作者】标题.mp4").read_bytes(), b"bytes")
        kept = video.scan_and_update()["videos"][0]
        self.assertEqual(kept["title"], "改过的标题")
        self.assertEqual(kept["author"], "手填作者")
        self.assertEqual(kept["dance"], "花吻")
        self.assertEqual(kept["cast"], "single")
        self.assertEqual(kept["playCount"], 7)

    def test_clearing_details_reverts_to_the_file_name(self):
        (self.root / "【作者】标题.mp4").write_bytes(b"bytes")
        video.upsert_local_video(
            "【作者】标题.mp4",
            {"title": "改过的标题", "titleLocked": True, "dance": "花吻", "cast": "group", "playCount": 2},
        )
        response = self.client().put(
            "/api/video/details",
            json={"fileName": "【作者】标题.mp4", "title": "", "author": "", "dance": "", "cast": ""},
        )
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["title"], "标题")
        self.assertEqual(row["author"], "作者")
        self.assertNotIn("titleLocked", row)
        self.assertNotIn("dance", row)
        self.assertNotIn("cast", row)
        self.assertEqual(row["playCount"], 2)
        kept = video.scan_and_update()["videos"][0]
        self.assertEqual(kept["title"], "标题")
        self.assertNotIn("dance", kept)

    def test_invalid_edit_leaves_the_row_unchanged(self):
        (self.root / "clip.mp4").write_bytes(b"bytes")
        video.upsert_local_video("clip.mp4", {"playCount": 3})
        client = self.client()
        missing = client.put("/api/video/details", json={"fileName": "missing.mp4", "title": "无"})
        self.assertEqual(missing.status_code, 404, missing.text)
        rejected = client.put("/api/video/details", json={"fileName": "clip.mp4", "cast": "trio"})
        self.assertEqual(rejected.status_code, 400, rejected.text)
        stored = video.read_video_info()["videos"][0]
        self.assertEqual(stored["playCount"], 3)
        self.assertNotIn("cast", stored)

    def test_network_edit_keeps_the_url(self):
        item = video.add_network_video("https://example.com/a.mp4", "旧标题", "旧作者")
        response = self.client().put(
            "/api/video/details",
            json={"fileName": item["fileName"], "title": "", "author": "", "dance": "花吻", "cast": "group"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["video"]
        self.assertEqual(row["fileName"], item["fileName"])
        self.assertEqual(row["url"], "https://example.com/a.mp4")
        self.assertEqual(row["title"], "旧标题")
        self.assertEqual(row["author"], "")
        self.assertEqual(row["dance"], "花吻")
        self.assertEqual(row["cast"], "group")
        self.assertEqual(row["playCount"], 0)

    def test_delete_local_video_removes_file_catalog_and_cover(self):
        (self.root / "clip.mp4").write_bytes(b"clip")
        (self.root / "keep.mp4").write_bytes(b"keep")
        video.upsert_local_video("clip.mp4", {"playCount": 4, "title": "片段", "titleLocked": True})
        video.upsert_local_video("keep.mp4", {})
        network = video.add_network_video("https://example.com/a.mp4", "网络", "作者")
        cache = self.root / "covers"
        with patch.object(video_thumbnail, "CACHE_DIR", cache):
            _, cover, _ = video_thumbnail._thumbnail_source("clip.mp4")
            cover.parent.mkdir(parents=True, exist_ok=True)
            cover.write_bytes(b"jpg")
            cover.with_suffix(".failed").write_bytes(b"")
            response = self.client().delete("/api/video/local/clip.mp4")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertFalse(cover.exists())
            self.assertFalse(cover.with_suffix(".failed").exists())
        self.assertFalse((self.root / "clip.mp4").exists())
        self.assertEqual((self.root / "keep.mp4").read_bytes(), b"keep")
        names = [item["fileName"] for item in video.read_video_info()["videos"]]
        self.assertNotIn("clip.mp4", names)
        self.assertIn("keep.mp4", names)
        self.assertIn(network["fileName"], names)
        self.assertEqual(video.scan_and_update()["totalVideos"], 2)
        missing = self.client().delete("/api/video/local/clip.mp4")
        self.assertEqual(missing.status_code, 404, missing.text)
        video.upsert_local_video("gone.mp4", {})
        removed = self.client().delete("/api/video/local/gone.mp4")
        self.assertEqual(removed.status_code, 200, removed.text)
        self.assertNotIn("gone.mp4", [item["fileName"] for item in video.read_video_info()["videos"]])

    def test_delete_rejects_network_rows_and_unlisted_files(self):
        (self.root / "notes.txt").write_text("notes", encoding="utf-8")
        (self.root / "orphan.mp4").write_bytes(b"orphan")
        item = video.add_network_video("https://example.com/a.mp4", "网络", "作者")
        client = self.client()
        network = client.delete(f"/api/video/local/{item['fileName']}")
        self.assertEqual(network.status_code, 404, network.text)
        notes = client.delete("/api/video/local/notes.txt")
        self.assertEqual(notes.status_code, 404, notes.text)
        orphan = client.delete("/api/video/local/orphan.mp4")
        self.assertEqual(orphan.status_code, 404, orphan.text)
        hidden = client.delete("/api/video/local/.uploads/secret.mp4")
        self.assertEqual(hidden.status_code, 404, hidden.text)
        self.assertTrue((self.root / "notes.txt").is_file())
        self.assertEqual((self.root / "orphan.mp4").read_bytes(), b"orphan")
        self.assertEqual(video.read_video_info()["videos"][0]["url"], "https://example.com/a.mp4")


if __name__ == "__main__":
    unittest.main()
