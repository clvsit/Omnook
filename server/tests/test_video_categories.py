import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from routers.video import router
from services import video

URL = "/api/video/categories"


def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


class VideoLibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for key, path in (("VIDEO_DIR", root), ("VIDEO_INFO_FILE", root / "videos.json")):
            override = patch.object(video, key, path)
            override.start()
            self.addCleanup(override.stop)
        (root / "a.mp4").touch()
        video.scan_and_update()
        self.network = video.add_network_video("https://example.org/b.mp4")["fileName"]
        self.a, self.b = client(), client()
        self.revision = self.a.get(URL).json()["revision"]

    def change(self, action, **fields):
        result = self.a.post(URL, json=dict(action=action, revision=self.revision, **fields))
        self.assertEqual(result.status_code, 200, result.text)
        self.revision = result.json()["revision"]
        return result.json()

    def test_viewing_survives_scan_and_independent_device_updates(self):
        from services.home import _continue_video
        url = "/api/video/viewing"
        point = {"time": 12.75, "progress": 25.5}
        self.assertEqual(self.a.put(url, json=dict(fileName="a.mp4", favorite=True)).status_code, 200)
        self.assertEqual(self.b.put(url, json=dict(fileName="a.mp4", resume=point)).status_code, 200)
        video.update_play_info("a.mp4", last_played="2026-12-15T11:30:00")
        video.scan_and_update()
        state = client().get(url).json()
        self.assertEqual(state["favorites"], ["a.mp4"])
        self.assertEqual(state["progress"]["a.mp4"], point)
        self.assertEqual(_continue_video()["resume"], point)
        self.assertEqual(self.b.get(url, params={"revision": state["revision"]}).json(), {"revision": state["revision"]})
        self.assertEqual(self.a.get(URL).json()["revision"], self.revision)
        self.assertEqual(self.b.put(url, json=dict(fileName="a.mp4", favorite=False)).status_code, 200)
        legacy = dict(favorites=["a.mp4", self.network], progress={
            "a.mp4": dict(time=2, progress=4), self.network: dict(time=0, progress=100)})
        for _ in range(2):
            imported = self.a.post(url + "/import", json=legacy).json()
            self.assertEqual(imported["favorites"], [self.network])
            self.assertEqual(imported["progress"]["a.mp4"], point)
            self.assertEqual(imported["progress"][self.network]["progress"], 100)
        video.delete_network_video(self.network)
        self.assertEqual(self.b.get(url).json()["favorites"], [])
        self.assertNotIn(self.network, self.b.get(url).json()["progress"])

    def test_viewing_rejects_invalid_points_and_deleted_files(self):
        url = "/api/video/viewing"
        for point in [dict(time=-1, progress=0), dict(time=2, progress=101)]:
            self.assertEqual(self.a.put(url, json=dict(fileName="a.mp4", resume=point)).status_code, 422)
        self.assertEqual(self.b.put(url, json=dict(fileName="missing", favorite=True)).status_code, 404)
        self.assertEqual(self.b.get(url).json()["progress"], {})

    def test_sync_and_conflicts(self):
        old = self.revision
        cid = self.change("create", name="旅行")["id"]
        self.assertEqual(self.b.post(URL, json=dict(action="delete", revision=old, id=cid)).status_code, 409)
        self.change("rename", id=cid, name="周末")
        state = self.change("assign", id=cid, files=["a.mp4", self.network])
        video.scan_and_update()
        self.assertEqual(client().get(URL).json()["files"], state["files"])
        self.assertEqual(self.b.get(URL, params={"revision": self.revision}).json(), {"revision": self.revision})
        self.assertEqual(self.change("delete", id=cid)["files"], [])
        self.assertEqual(len(video.read_video_info()["videos"]), 2)

    def test_import_and_details(self):
        cid = self.change("create", name="已有")["id"]
        body = dict(fileName="a.mp4", title="新标题", categoryId=cid, categoryRevision=self.revision)
        self.assertEqual(self.b.put("/api/video/details", json=body).status_code, 200)
        self.assertEqual(self.b.put("/api/video/details", json=body).status_code, 409)
        self.revision = self.a.get(URL).json()["revision"]
        for _ in range(2):
            state = self.change("import", categories=[dict(id="old", name="旧分类")],
                                assignments=[["a.mp4", "old"], [self.network, "old"]])
            self.assertEqual(len(state["categories"]), 2)
            self.assertEqual(dict(state["files"])["a.mp4"], cid)
            self.assertNotEqual(dict(state["files"])[self.network], cid)
        video.delete_network_video(self.network)
        self.assertEqual(self.b.get(URL).json()["files"], [["a.mp4", cid]])

    def test_invalid_changes_are_atomic(self):
        cid = self.change("create", name="Test")["id"]
        for change in [dict(action="assign", id=cid, files=["a.mp4", "missing"]),
                       dict(action="create", name=" test "), dict(action="rename", id=cid, name=" ")]:
            self.assertEqual(self.a.post(URL, json=dict(revision=self.revision, **change)).status_code, 400)
        self.assertEqual(self.b.get(URL).json()["revision"], self.revision)

