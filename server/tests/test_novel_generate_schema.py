from __future__ import annotations

import json as json_lib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from novel.prompts import BIBLE_SCHEMA, OUTLINE_SCHEMA
from services import xai_client

BIBLE_JSON = {
    "style_notes": "冷、短句、留白。",
    "world_notes": "渡口售票处连通未完成的一生。",
    "characters": [
        {
            "name": "林晚",
            "role": "售票员",
            "aliases": "晚姐",
            "appearance": "深色外套",
            "personality": "克制",
            "goals": "查清船票来历",
            "secrets": "自己也有一张过期票",
        }
    ],
}

OUTLINE_JSON = {
    "beats": [
        {"title": "渡口", "summary": "售票员发现过期船票会通向别人没做完的一生。", "pov": "林晚"},
        {"title": "第一张票", "summary": "她跟着票走进一场未完成的告别。", "pov": "林晚"},
        {"title": "回程", "summary": "她决定留下一张空白票给下一个夜航的人。", "pov": "林晚"},
    ]
}


def walk_objects(node):
    if isinstance(node, dict):
        if node.get("type") == "object" or "properties" in node:
            yield node
        for value in node.values():
            yield from walk_objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk_objects(value)


class RecordingClient:
    last = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        payload = json or {}
        name = ((payload.get("response_format") or {}).get("json_schema") or {}).get("name")
        body = OUTLINE_JSON if name == "novel_outline" else BIBLE_JSON
        RecordingClient.last = {"url": url, "json": payload, "headers": headers, "client": self.kwargs}
        return httpx.Response(
            200,
            json={
                "id": "cmpl-test",
                "model": "grok-4.7",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json_lib.dumps(body, ensure_ascii=False)},
                    }
                ],
                "usage": {
                    "prompt_tokens": 40,
                    "completion_tokens": 80,
                    "completion_tokens_details": {"reasoning_tokens": 12},
                },
            },
        )


def assert_outbound_schema(testcase, payload, name):
    testcase.assertEqual(payload["search_parameters"], {"mode": "off"})
    testcase.assertIn("max_completion_tokens", payload)
    testcase.assertNotIn("max_tokens", payload)
    testcase.assertNotIn("tools", payload)
    testcase.assertNotIn("tool_choice", payload)
    testcase.assertEqual(payload["model"], "grok-4.7")
    testcase.assertEqual(payload["reasoning_effort"], "medium")
    schema = payload["response_format"]
    testcase.assertEqual(schema["type"], "json_schema")
    testcase.assertEqual(schema["json_schema"]["name"], name)
    testcase.assertTrue(schema["json_schema"]["strict"])
    for node in walk_objects(schema["json_schema"]["schema"]):
        testcase.assertIs(node.get("additionalProperties"), False)


class NovelGenerateSchemaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from novel import database as novel_db

        self.root = Path(tempfile.mkdtemp())
        self.patches = [
            patch("novel.config.NOVEL_DIR", self.root),
            patch("novel.database.NOVEL_DIR", self.root),
            patch("novel.repository.NOVEL_DIR", self.root),
            patch.object(xai_client, "get_api_key", return_value="sk-test"),
            patch.object(
                xai_client,
                "_novels_settings",
                return_value={
                    "enabled": True,
                    "http_proxy": None,
                    "api_key_env": "XAI_API_KEY",
                    "model": "grok-4.7",
                    "outline_model": "grok-4.7",
                    "base_url": "https://api.x.ai/v1",
                    "max_output_tokens": 8192,
                    "reasoning_effort": "low",
                    "outline_reasoning_effort": "medium",
                },
            ),
            patch.object(xai_client.httpx, "AsyncClient", RecordingClient),
        ]
        for item in self.patches:
            item.start()
        await novel_db.close_database()
        novel_db.reset_engine()
        await novel_db.initialize_database()
        self.factory = novel_db.get_session_factory()
        RecordingClient.last = None

    async def asyncTearDown(self):
        from novel import database as novel_db

        await novel_db.close_database()
        for item in self.patches:
            item.stop()

    async def _create_project(self):
        from novel.repository import NovelRepository

        async with self.factory() as session:
            repo = NovelRepository(session)
            project = await repo.create_project(
                {
                    "title": "夜航船",
                    "genre": "都市奇幻",
                    "premise": "渡口售票员发现每张过期船票都通向别人没做完的一生。",
                    "target_chapters": 16,
                }
            )
            await session.commit()
            return project.id

    async def test_bible_schema_on_wire_and_does_not_apply(self):
        from novel.generate import generate_bible
        from novel.models import Character, GenerationJob
        from novel.repository import NovelRepository

        project_id = await self._create_project()
        result = await generate_bible(project_id)
        payload = RecordingClient.last["json"]
        assert_outbound_schema(self, payload, "novel_bible")
        self.assertEqual(payload["response_format"], BIBLE_SCHEMA)
        self.assertEqual(result["suggestion"]["styleNotes"], BIBLE_JSON["style_notes"])
        self.assertEqual(result["suggestion"]["characters"][0]["name"], "林晚")
        self.assertEqual(result["job"]["kind"], "bible")
        self.assertEqual(result["job"]["status"], "done")

        async with self.factory() as session:
            repo = NovelRepository(session)
            bible = await repo.get_bible(project_id)
            self.assertEqual(bible["styleNotes"], "")
            self.assertEqual(bible["characters"], [])
            jobs = list((await session.scalars(select(GenerationJob))).all())
            chars = list((await session.scalars(select(Character))).all())
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].kind, "bible")
        self.assertEqual(jobs[0].status, "done")
        self.assertEqual(jobs[0].request_json, {"kind": "bible", "model": "grok-4.7"})
        self.assertEqual(chars, [])

    async def test_outline_schema_on_wire_and_does_not_apply(self):
        from novel.generate import generate_outline
        from novel.repository import NovelRepository

        project_id = await self._create_project()
        result = await generate_outline(project_id)
        payload = RecordingClient.last["json"]
        assert_outbound_schema(self, payload, "novel_outline")
        self.assertEqual(payload["response_format"], OUTLINE_SCHEMA)
        self.assertEqual(len(result["suggestion"]["beats"]), 3)
        self.assertEqual(result["suggestion"]["beats"][0]["title"], "渡口")

        async with self.factory() as session:
            repo = NovelRepository(session)
            outline = await repo.get_outline(project_id)
            chapters = await repo.list_chapters(project_id)
        self.assertEqual(outline["beats"], [])
        self.assertEqual(chapters, [])

    async def test_http_generate_bible_and_missing_key(self):
        from novel.routes import register_novel_routes

        project_id = await self._create_project()
        app = FastAPI()
        register_novel_routes(app)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(f"/api/novels/projects/{project_id}/generate/bible")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["suggestion"]["characters"][0]["name"], "林晚")
        assert_outbound_schema(self, RecordingClient.last["json"], "novel_bible")

        with patch.object(xai_client, "get_api_key", return_value=None):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                missing = await client.post(f"/api/novels/projects/{project_id}/generate/outline")
        self.assertEqual(missing.status_code, 503)
        self.assertIn("XAI_API_KEY", missing.json()["detail"])

        with patch.object(xai_client, "_novels_settings", return_value={"enabled": False, "api_key_env": "XAI_API_KEY", "http_proxy": None, "model": "grok-4.7", "outline_model": "grok-4.7", "base_url": "https://api.x.ai/v1", "max_output_tokens": 8192, "reasoning_effort": "low", "outline_reasoning_effort": "medium"}):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                closed = await client.post(f"/api/novels/projects/{project_id}/generate/bible")
        self.assertEqual(closed.status_code, 404)
