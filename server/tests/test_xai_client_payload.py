from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from novel.prompts import BIBLE_SCHEMA, OUTLINE_SCHEMA, SUMMARY_SCHEMA
from services import xai_client


def assert_locked_payload(testcase: unittest.TestCase, payload: dict) -> None:
    testcase.assertEqual(payload["search_parameters"], {"mode": "off"})
    testcase.assertIn("max_completion_tokens", payload)
    testcase.assertNotIn("max_tokens", payload)
    testcase.assertNotIn("tools", payload)
    testcase.assertNotIn("tool_choice", payload)


def walk_objects(node):
    if isinstance(node, dict):
        if node.get("type") == "object" or "properties" in node:
            yield node
        for value in node.values():
            yield from walk_objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk_objects(value)


class BuildPayloadTests(unittest.TestCase):
    def test_invariants_are_hardcoded(self):
        payload = xai_client.build_chat_payload(
            messages=[{"role": "user", "content": "hi"}],
            model="grok-4.7",
            max_completion_tokens=8192,
            reasoning_effort="medium",
            response_format=BIBLE_SCHEMA,
        )
        assert_locked_payload(self, payload)
        self.assertEqual(payload["model"], "grok-4.7")
        self.assertEqual(payload["reasoning_effort"], "medium")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["response_format"]["json_schema"]["name"], "novel_bible")
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])

    def test_schemas_name_and_additional_properties_false(self):
        for schema, name in (
            (BIBLE_SCHEMA, "novel_bible"),
            (OUTLINE_SCHEMA, "novel_outline"),
            (SUMMARY_SCHEMA, "chapter_summary"),
        ):
            self.assertEqual(schema["type"], "json_schema")
            self.assertEqual(schema["json_schema"]["name"], name)
            self.assertTrue(schema["json_schema"]["strict"])
            objects = list(walk_objects(schema["json_schema"]["schema"]))
            self.assertGreaterEqual(len(objects), 1)
            for node in objects:
                self.assertIs(node.get("additionalProperties"), False)


class ChatHttpTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_posts_locked_json_schema_body(self):
        captured = {}

        class DummyClient:
            def __init__(self, **kwargs):
                captured["client"] = kwargs

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, json=None, headers=None):
                captured["url"] = url
                captured["json"] = json
                captured["headers"] = headers
                return httpx.Response(
                    200,
                    json={
                        "id": "cmpl-test",
                        "model": "grok-4.7",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "stop",
                                "message": {
                                    "role": "assistant",
                                    "content": json_lib_dumps(
                                        {
                                            "style_notes": "冷",
                                            "world_notes": "渡口",
                                            "characters": [],
                                        }
                                    ),
                                },
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 9,
                            "completion_tokens": 4,
                            "completion_tokens_details": {"reasoning_tokens": 3},
                        },
                    },
                )

        def json_lib_dumps(value):
            return json.dumps(value, ensure_ascii=False)

        settings = {
            "enabled": True,
            "http_proxy": None,
            "api_key_env": "XAI_API_KEY",
            "model": "grok-4.7",
            "outline_model": "grok-4.7",
            "base_url": "https://api.x.ai/v1",
            "max_output_tokens": 8192,
            "reasoning_effort": "low",
            "outline_reasoning_effort": "medium",
        }
        with (
            patch.object(xai_client, "_novels_settings", return_value=settings),
            patch.object(xai_client, "get_api_key", return_value="sk-test"),
            patch.object(xai_client.httpx, "AsyncClient", DummyClient),
        ):
            result = await xai_client.chat(
                messages=[{"role": "system", "content": "sys"}, {"role": "user", "content": "user"}],
                response_format=BIBLE_SCHEMA,
                reasoning_effort="medium",
            )

        payload = captured["json"]
        assert_locked_payload(self, payload)
        self.assertEqual(captured["url"], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(payload["response_format"]["json_schema"]["name"], "novel_bible")
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])
        for node in walk_objects(payload["response_format"]["json_schema"]["schema"]):
            self.assertIs(node.get("additionalProperties"), False)
        self.assertEqual(payload["reasoning_effort"], "medium")
        self.assertTrue(str(captured["headers"]["Authorization"]).startswith("Bearer "))
        self.assertEqual(result["parsed"]["style_notes"], "冷")
        self.assertEqual(result["usage"]["reasoning_tokens"], 3)
        blob = json.dumps(result)
        self.assertNotIn("sk-test", blob)
        self.assertNotIn("sk-test", json.dumps(payload))


class StreamPayloadTests(unittest.TestCase):
    def test_stream_includes_usage_option_and_temperature(self):
        payload = xai_client.build_chat_payload(
            messages=[{"role": "user", "content": "hi"}],
            model="grok-4.7",
            max_completion_tokens=8192,
            reasoning_effort="low",
            stream=True,
            temperature=0.85,
        )
        assert_locked_payload(self, payload)
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["stream_options"], {"include_usage": True})
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["temperature"], 0.85)
        self.assertNotIn("response_format", payload)

    def test_decode_stream_swallows_done_and_reasoning(self):
        self.assertIsNone(xai_client.decode_stream_data("[DONE]"))
        self.assertIsNone(xai_client.decode_stream_data(" data: nope "))
        self.assertIsNone(
            xai_client.decode_stream_data(
                json.dumps({"choices": [{"delta": {"reasoning_content": "思考中"}, "index": 0}]})
            )
        )
        decoded = xai_client.decode_stream_data(
            json.dumps({"choices": [{"delta": {"content": "雾先"}, "index": 0}]})
        )
        self.assertEqual(decoded["text"], "雾先")
        finished = xai_client.decode_stream_data(
            json.dumps({"choices": [{"delta": {}, "finish_reason": "stop", "index": 0}]})
        )
        self.assertEqual(finished["finish_reason"], "stop")
        usage = xai_client.decode_stream_data(
            json.dumps(
                {
                    "choices": [],
                    "usage": {
                        "prompt_tokens": 11,
                        "completion_tokens": 4,
                        "completion_tokens_details": {"reasoning_tokens": 2},
                    },
                }
            )
        )
        self.assertEqual(usage["usage"]["prompt_tokens"], 11)
        self.assertEqual(usage["usage"]["reasoning_tokens"], 2)


class StreamChatHttpTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_chat_posts_locked_streaming_body(self):
        captured = {}

        class FakeResponse:
            status_code = 200

            async def aiter_lines(self):
                yield 'data: {"choices":[{"delta":{"content":"雾"},"index":0}]}'
                yield 'data: {"choices":[{"delta":{},"finish_reason":"stop","index":0}]}'
                yield 'data: {"usage":{"prompt_tokens":3,"completion_tokens":1,"completion_tokens_details":{"reasoning_tokens":0}}}'
                yield "data: [DONE]"

            async def aclose(self):
                return None

        class StreamCM:
            async def __aenter__(self):
                return FakeResponse()

            async def __aexit__(self, *args):
                return False

        class DummyClient:
            def __init__(self, **kwargs):
                captured["client"] = kwargs

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def stream(self, method, url, json=None, headers=None):
                captured["method"] = method
                captured["url"] = url
                captured["json"] = json
                captured["headers"] = headers
                return StreamCM()

        settings = {
            "enabled": True,
            "http_proxy": None,
            "api_key_env": "XAI_API_KEY",
            "model": "grok-4.7",
            "outline_model": "grok-4.7",
            "base_url": "https://api.x.ai/v1",
            "max_output_tokens": 8192,
            "reasoning_effort": "low",
            "outline_reasoning_effort": "medium",
        }
        with (
            patch.object(xai_client, "_novels_settings", return_value=settings),
            patch.object(xai_client, "get_api_key", return_value="sk-test"),
            patch.object(xai_client.httpx, "AsyncClient", DummyClient),
        ):
            chunks = [
                item
                async for item in xai_client.stream_chat(
                    messages=[{"role": "user", "content": "写"}],
                    reasoning_effort="low",
                    temperature=0.85,
                )
            ]

        payload = captured["json"]
        assert_locked_payload(self, payload)
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["url"], "https://api.x.ai/v1/chat/completions")
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["stream_options"], {"include_usage": True})
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["temperature"], 0.85)
        self.assertFalse(captured["client"].get("trust_env", True))
        texts = [item["text"] for item in chunks if item.get("text")]
        self.assertEqual(texts, ["雾"])
        self.assertTrue(any(item.get("finish_reason") == "stop" for item in chunks))
        self.assertNotIn("sk-test", json.dumps(payload))
