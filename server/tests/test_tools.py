import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from routers import tools


class WheelTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        mock = patch.object(tools, "TOOLS_FILE", Path(folder.name) / "tools.json")
        mock.start()
        self.addCleanup(mock.stop)
        app = FastAPI()
        app.include_router(tools.router)
        self.a, self.b = TestClient(app), TestClient(app)
        self.url = "/api/tools/choice-wheel"

    def test_shared_history(self):
        self.a.patch(self.url, json={"favorite": True})
        for i in range(10):
            event = {"spin": {"id": str(i), "label": "A", "source": "Lunch"}}
            self.a.patch(self.url, json=event)
            self.b.patch(self.url, json=event)
        data = self.b.get(self.url).json()
        self.assertEqual(data["uses"], 10)
        self.assertEqual([e["id"] for e in data["history"]], list("98765432"))
        self.b.patch(self.url, json={"clear": True})
        data = self.a.patch(self.url, json=event).json()
        self.assertEqual(data["history"], [])
        self.assertEqual(data["uses"], 0)
        self.assertTrue(data["favorite"])

    def test_merge(self):
        options = [{"label": c, "weight": 1} for c in "AB"]
        group = dict(id="a", name="Lunch", options=options)
        draft = dict(selectedGroupId="a", options=options)
        self.a.patch(self.url, json=dict(groups=[group], draft=draft, stars={"a": True}))
        other = dict(group, id="b", options=options[::-1])
        self.assertEqual(self.b.patch(self.url, json=dict(groups=[other])).status_code, 409)
        for _ in range(2):
            self.b.patch(self.url, json=dict(groups=[other], legacy=True, draft=dict(options=[])))
        data = self.a.get(self.url).json()
        self.assertEqual(len(data["groups"]), 2)
        self.assertEqual(data["stars"], ["a"])
        self.assertEqual(data["draft"]["selectedGroupId"], "a")
        data = self.b.patch(self.url, json=dict(removed=["a"])).json()
        self.assertEqual(data["stars"], [])
        self.assertEqual(data["draft"]["selectedGroupId"], "")

