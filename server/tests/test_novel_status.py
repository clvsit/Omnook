from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import xai_client


class KeyLoadingTests(unittest.TestCase):
    def test_dotenv_reads_exact_key_and_ignores_others(self):
        root = Path(tempfile.mkdtemp())
        env_path = root / ".env"
        env_path.write_text(
            "# comment\nBOOKLIGHT_HTTP_PROXY=http://example\nXAI_API_KEY=\"sk-test-novel\"\n",
            encoding="utf-8",
        )
        self.assertEqual(xai_client.read_dotenv_key("XAI_API_KEY", env_path), "sk-test-novel")
        self.assertIsNone(xai_client.read_dotenv_key("MISSING", env_path))

    def test_environ_wins_over_dotenv(self):
        root = Path(tempfile.mkdtemp())
        env_path = root / ".env"
        env_path.write_text("XAI_API_KEY=from-file\n", encoding="utf-8")
        with patch.dict(os.environ, {"XAI_API_KEY": "from-env"}):
            self.assertEqual(xai_client.get_api_key("XAI_API_KEY", env_path), "from-env")


class NovelStatusTests(unittest.TestCase):
    def test_missing_key_is_unauthenticated_and_does_not_leak(self):
        with (
            patch.object(xai_client, "get_api_key", return_value=None),
            patch.object(xai_client, "_novels_settings", return_value={
                "enabled": True,
                "http_proxy": "http://127.0.0.1:7890",
                "api_key_env": "XAI_API_KEY",
                "model": "grok-4.7",
                "base_url": "https://api.x.ai/v1",
                "max_output_tokens": 8192,
            }),
        ):
            payload = xai_client.status()
        self.assertTrue(payload["enabled"])
        self.assertFalse(payload["authenticated"])
        self.assertFalse(payload["available"])
        self.assertEqual(payload["provider"], "xai")
        self.assertEqual(payload["model"], "grok-4.7")
        blob = json.dumps(payload)
        self.assertNotIn("sk-", blob)
        self.assertNotRegex(blob, r"from-env|from-file|api_key")

    def test_authenticated_status_never_returns_key(self):
        with (
            patch.object(xai_client, "get_api_key", return_value="sk-secret-value"),
            patch.object(xai_client, "_novels_settings", return_value={
                "enabled": True,
                "http_proxy": "http://127.0.0.1:7890",
                "api_key_env": "XAI_API_KEY",
                "model": "grok-4.7",
                "base_url": "https://api.x.ai/v1",
                "max_output_tokens": 8192,
            }),
        ):
            payload = xai_client.status()
        self.assertTrue(payload["authenticated"])
        self.assertTrue(payload["available"])
        blob = json.dumps(payload)
        self.assertNotIn("sk-secret-value", blob)
        self.assertIn("7890", payload["message"])

    def test_disabled_flag(self):
        with (
            patch.object(xai_client, "get_api_key", return_value="sk-secret-value"),
            patch.object(xai_client, "_novels_settings", return_value={
                "enabled": False,
                "http_proxy": None,
                "api_key_env": "XAI_API_KEY",
                "model": "grok-4.7",
                "base_url": "https://api.x.ai/v1",
                "max_output_tokens": 8192,
            }),
        ):
            payload = xai_client.status()
        self.assertFalse(payload["enabled"])
        self.assertFalse(payload["available"])
        self.assertIn("关闭", payload["message"])

    def test_status_does_not_call_httpx(self):
        with (
            patch.dict("sys.modules", {"httpx": None}),
            patch.object(xai_client, "get_api_key", return_value=None),
        ):
            payload = xai_client.status()
        self.assertIn("authenticated", payload)


class NovelDatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_initialize_lists_empty_projects(self):
        from sqlalchemy import select

        from novel import database as novel_db
        from novel.models import Project

        root = Path(tempfile.mkdtemp())
        await novel_db.close_database()
        with patch("novel.config.NOVEL_DIR", root), patch("novel.database.NOVEL_DIR", root):
            novel_db.reset_engine()
            await novel_db.initialize_database()
            recovered = await novel_db.recover_orphans()
            self.assertEqual(recovered, 0)
            factory = novel_db.get_session_factory()
            async with factory() as session:
                rows = list((await session.scalars(select(Project))).all())
            self.assertEqual(rows, [])
            await novel_db.close_database()


if __name__ == "__main__":
    unittest.main()
