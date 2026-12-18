import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from routers.comic import router
from services import comic

URL = "/api/comics/reading"


class ComicReadingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(comic, "COMIC_FILE", Path(tmp.name) / "comics.json"))
        self.enterContext(patch.object(comic.image, "describe_images", return_value={"img": {"id": "img"}}))
        self.app = FastAPI()
        self.app.include_router(router)
        self.a, self.b = TestClient(self.app), TestClient(self.app)
        self.pages = [dict(id=p, originalId="img") for p in ("one", "two")]
        self.key = self.a.post("/api/comics", json=dict(title="短篇", pages=self.pages)).json()["id"]
        self.point = dict(pageId="two", offset=0.42, layout="single", clean=True, showText=True)

    def test_devices_and_editing(self):
        self.a.put(URL, json={"favorites": {self.key: True}}).raise_for_status()
        self.b.put(URL, json={"positions": {self.key: self.point}}).raise_for_status()
        state = TestClient(self.app).get(URL).json()
        self.assertEqual(state["favorites"], [self.key])
        self.assertEqual(state["positions"][self.key]["number"], 2)
        self.assertEqual(state["positions"][self.key]["offset"], 0.42)
        self.assertEqual(self.a.get(URL, params={"revision": state["revision"]}).json(), {"revision": state["revision"]})
        path = "/api/comics/" + self.key
        self.a.put(path, json=dict(title="调整页序", pages=self.pages[::-1], revision=1)).raise_for_status()
        state = self.b.get(URL).json()
        self.assertEqual(state["favorites"], [self.key])
        self.assertEqual(state["positions"][self.key]["number"], 1)
        self.b.put(URL, json={"favorites": {self.key: False}}).raise_for_status()
        self.assertFalse(self.a.get(URL).json()["favorites"])
        comic.delete_comic(self.key, 2)
        self.assertFalse(self.b.get(URL).json()["positions"])

    def test_legacy_and_invalid_changes(self):
        legacy = dict(legacy=True, positions={self.key: self.point, "removed": self.point})
        imported = self.a.put(URL, json=legacy).json()
        self.assertTrue(imported["positions"][self.key]["clean"])
        self.b.put(URL, json={"positions": {self.key: {"pageId": "one"}}}).raise_for_status()
        self.assertEqual(self.a.put(URL, json=legacy).json()["positions"][self.key]["pageId"], "one")
        bad = dict(favorites={self.key: True}, positions={self.key: {"pageId": "missing"}})
        self.assertEqual(self.a.put(URL, json=bad).status_code, 404)
        self.assertFalse(self.b.get(URL).json()["favorites"])
        self.assertEqual(self.b.put(URL, json={"positions": {self.key: dict(self.point, offset=2)}}).status_code, 422)

