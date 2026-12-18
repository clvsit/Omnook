import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from routers.article import router
from services import article, home

URL = "/api/articles/library/reading"


class ReadingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(patch.object(article, "ARTICLE_DIR", self.root))
        (self.root / "笔记").mkdir()
        self.path = "笔记/a & b.md"
        for path in (self.path, "other.txt"):
            (self.root / path).write_text("text", encoding="utf-8")
        self.app = FastAPI()
        self.app.include_router(router)
        self.a = TestClient(self.app)
        self.b = TestClient(self.app)

    def test_two_devices_and_resume(self):
        p = self.path
        point = dict(position=70, furthest=70, anchor=700, furthestAnchor=700)
        self.a.put(URL, json=dict(favorites={p: True}, progress={p: point}, recent=[p])).raise_for_status()
        state = self.b.get(URL).json()
        self.assertEqual(state["favorites"], [p])
        self.assertEqual(state["progress"][p], point)
        self.assertEqual(self.a.get(URL, params={"revision": state["revision"]}).json(), {"revision": state["revision"]})
        self.b.put(URL, json=dict(progress={p: dict(position=30, furthest=30, anchor=300)})).raise_for_status()
        self.assertEqual(self.a.get(URL).json()["progress"][p], dict(point, position=30, anchor=300))
        self.a.put(URL, json=dict(finished=[p, "other.txt"], favorites={p: False})).raise_for_status()
        legacy = dict(legacy=True, recent=["other.txt"], favorites={p: True}, progress={p: point})
        self.b.put(URL, json=legacy).raise_for_status()
        loaded = TestClient(self.app).get(URL).json()
        self.assertEqual(loaded["favorites"], [])
        self.assertEqual(loaded["progress"][p]["anchor"], 300)
        self.assertEqual(loaded["progress"][p]["furthest"], 100)
        self.assertEqual(loaded["progress"]["other.txt"]["furthest"], 100)
        self.assertEqual(article.last_read_article()["path"], p)
        self.assertIn("path=", home._href("/articles", path=p))
        article.update_article(p, new_title="新名字")
        self.assertEqual(article.last_read_article()["path"], "新名字.md")
        self.assertEqual(self.a.get(URL).json()["progress"]["新名字.md"]["anchor"], 300)
        article.delete_article("新名字.md")
        self.assertNotIn(p, self.a.get(URL).json()["progress"])
        self.assertEqual(article.last_read_article()["path"], "other.txt")

    def test_invalid_records(self):
        self.assertEqual(self.a.put(URL, json={"progress": {self.path: {"position": -1, "furthest": 120}}}).status_code, 422)
        state = self.b.put(URL, json={"favorites": {"../other.txt": True, "reading.json": True}}).json()
        self.assertEqual(state["favorites"], [])
        self.assertIsNone(article.last_read_article())

