from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from quest.config import Settings
from quest.routes import register_quest_routes


CLIENT_EXPORT = {
    "schema_version": 1,
    "exported_at": "2026-12-03T00:00:00+08:00",
    "player": {
        "nickname": "旅人",
        "totalXp": 12,
        "coins": 4,
        "currentStreak": 2,
        "longestStreak": 5,
        "lastActiveDate": "2026-12-03",
    },
    "tasks": [
        {
            "id": "task-water",
            "title": "喝水",
            "note": "",
            "type": "habit",
            "difficulty": "easy",
            "status": "active",
            "plannedDate": None,
            "dueDate": None,
            "weekdays": [],
            "targetCount": 4,
            "focusDate": None,
            "checkIns": [],
            "createdAt": "2026-12-01T08:00:00+08:00",
        }
    ],
    "rewards": [],
    "penalties": [],
    "penaltyRecords": [],
    "events": [
        {
            "id": "event-water",
            "type": "habit_checked",
            "title": "喝水",
            "detail": "今日第 1 / 4 次",
            "xpDelta": 10,
            "coinDelta": 5,
            "occurredAt": "2026-12-03T08:00:00+08:00",
            "localDate": "2026-12-03",
        }
    ],
    "reviews": {},
}


class QuestImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        app = FastAPI()
        register_quest_routes(
            app,
            Settings(project_root=root, data_dir=root / "questday", frontend_dist=root / "dist"),
        )
        self.client = TestClient(app)
        self.state_path = root / "questday" / "state.json"
        self.backup_dir = root / "questday" / "backups"

    def tearDown(self):
        self.temp.cleanup()

    def test_settings_export_replaces_state_and_keeps_a_backup(self):
        response = self.client.post("/api/v1/data/import", json=CLIENT_EXPORT)
        self.assertEqual(response.status_code, 200, response.text)
        saved = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["player"]["nickname"], "旅人")
        self.assertEqual(saved["settings"]["nickname"], "旅人")
        self.assertEqual(saved["tasks"][0]["title"], "喝水")
        self.assertEqual(saved["events"][0]["entity_id"], "")
        self.assertNotIn("exported_at", saved)
        self.assertEqual(len(list(self.backup_dir.glob("state-*.json"))), 1)

        bootstrap = self.client.get("/api/v1/bootstrap")
        self.assertEqual(bootstrap.status_code, 200, bootstrap.text)
        self.assertEqual(bootstrap.json()["player"]["nickname"], "旅人")
        self.assertEqual(bootstrap.json()["tasks"][0]["title"], "喝水")

        preview = self.client.post("/api/v1/data/import/validate", json=CLIENT_EXPORT)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()["tasks"], 1)
        self.assertEqual(preview.json()["events"], 1)

    def test_disk_snapshot_can_be_imported_again(self):
        self.client.post("/api/v1/data/import", json=CLIENT_EXPORT)
        snapshot = json.loads(self.state_path.read_text(encoding="utf-8"))
        snapshot["player"]["nickname"] = "回档"
        snapshot["settings"]["nickname"] = "回档"
        response = self.client.post("/api/v1/data/import", json=snapshot)
        self.assertEqual(response.status_code, 200, response.text)
        bootstrap = self.client.get("/api/v1/bootstrap")
        self.assertEqual(bootstrap.json()["player"]["nickname"], "回档")
        self.assertEqual(len(list(self.backup_dir.glob("state-*.json"))), 2)

    def test_rejects_incomplete_or_unknown_files(self):
        empty = self.client.post("/api/v1/data/import", json={})
        self.assertEqual(empty.status_code, 400)
        self.assertIn("没有 QuestDay", empty.json()["error"]["message"])

        future = self.client.post("/api/v1/data/import", json={"schema_version": 2, "player": {"nickname": "旅人"}})
        self.assertEqual(future.status_code, 400)
        self.assertIn("v1", future.json()["error"]["message"])

        daily = self.client.post(
            "/api/v1/data/import",
            json={
                "schema_version": 1,
                "player": {"nickname": "旅人"},
                "tasks": [{"id": "t", "title": "晨间", "type": "daily", "weekdays": []}],
            },
        )
        self.assertEqual(daily.status_code, 400)
        self.assertIn("weekday", daily.json()["error"]["message"])
        self.assertEqual(json.loads(self.state_path.read_text(encoding="utf-8"))["player"]["nickname"], "冒险者")


if __name__ == "__main__":
    unittest.main()
