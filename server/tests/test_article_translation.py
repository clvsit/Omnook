from __future__ import annotations

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import article, article_translate
from services.rss_grok_cli import text_from_stdout


SOURCE = """# Spring

Hello world.

```js
console.log(1)
```

![cover](a.png)

- one
- two
"""


class ArticleTranslationTests(unittest.TestCase):
    def tearDown(self):
        article_translate.reset_translation_jobs()

    def test_manual_translation_round_trip_empty_and_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'note.md'
            source.write_text(SOURCE, encoding='utf-8')
            with patch('services.article.ARTICLE_DIR', root):
                initial = article_translate.snapshot('note.md')
                self.assertIsNone(initial['draft'])
                saved = article_translate.save_translation_draft('note.md', '# 手工译文\n\n你好。', 'zh', initial['sourceHash'], 0)
                self.assertEqual(saved['draft']['revision'], 1)
                self.assertEqual(article_translate.snapshot('note.md')['draft']['content'], '# 手工译文\n\n你好。')
                self.assertEqual(source.read_text(encoding='utf-8'), SOURCE)
                with self.assertRaises(article_translate.TranslationError) as conflict:
                    article_translate.save_translation_draft('note.md', '旧窗口内容', 'zh', initial['sourceHash'], 0)
                self.assertEqual(conflict.exception.status_code, 409)
                article_translate.save_translation_draft('note.md', '', 'zh', initial['sourceHash'], 1)
                self.assertEqual(article_translate.snapshot('note.md')['draft']['content'], '')
                source.write_text(SOURCE + '\nNew paragraph.', encoding='utf-8')
                self.assertTrue(article_translate.snapshot('note.md')['draft']['stale'])
                with self.assertRaises(article_translate.TranslationError):
                    article_translate.save_translation_draft('note.md', 'stale', 'zh', initial['sourceHash'], 2)
                article.delete_library_article('note.md')
                self.assertEqual(list((root / 'translations').glob('*.json')), [])

    def test_ai_cache_cannot_overwrite_handwritten_draft(self):
        async def scenario():
            gate = asyncio.Event()
            async def translator(*args):
                await gate.wait()
                return '@@BLOCK-0@@\nAI 译文', 'test-model'
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'note.md').write_text('Hello from a source article.', encoding='utf-8')
                with patch('services.article.ARTICLE_DIR', root):
                    source_hash = article_translate.snapshot('note.md')['sourceHash']
                    article_translate.save_translation_draft('note.md', '手工修改', 'zh', source_hash, 0)
                    await article_translate.start_translation('note.md', 'zh', True, translator, force=True)
                    with self.assertRaises(article_translate.TranslationError):
                        article_translate.save_translation_draft('note.md', 'AI 正在运行', 'zh', source_hash, 1)
                    gate.set()
                    await _wait('note.md')
                    state = article_translate.snapshot('note.md')
                    self.assertEqual(state['draft']['content'], '手工修改')
                    self.assertEqual(state['translatedContent'], 'AI 译文')
        asyncio.run(scenario())

    def test_partial_target_does_not_copy_untranslated_source(self):
        blocks = article_translate.split_blocks('# Heading\n\nUntranslated paragraph.')
        self.assertEqual(article_translate.assemble_translated(blocks, ['# 标题', None]), '# 标题')

    def test_draft_endpoint_validates_and_restores_content(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.article import router
        app = FastAPI()
        app.include_router(router)
        with tempfile.TemporaryDirectory() as tmp, patch('services.article.ARTICLE_DIR', Path(tmp)), TestClient(app) as client:
            (Path(tmp) / 'note.md').write_text('Hello world.', encoding='utf-8')
            state = client.get('/api/articles/library/translation/note.md').json()
            body = {'content': '你好，世界。', 'targetLang': 'zh', 'sourceHash': state['sourceHash'], 'revision': 0}
            self.assertEqual(client.put('/api/articles/library/translation/note.md', json=body).status_code, 200)
            self.assertEqual(client.get('/api/articles/library/translation/note.md').json()['draft']['content'], '你好，世界。')
            self.assertEqual(client.put('/api/articles/library/translation/note.md', json=body).status_code, 409)
            self.assertEqual(client.put('/api/articles/library/translation/note.md', json={**body, 'targetLang':'fr', 'revision':1}).status_code, 400)

    def test_blocks_keep_code_and_images_out_of_translation(self):
        blocks = article_translate.split_blocks(SOURCE)
        text = [block["text"] for block in blocks if block["kind"] == "text"]
        frozen = [block["text"] for block in blocks if block["kind"] == "frozen"]
        self.assertEqual(text, ["# Spring", "Hello world.", "- one\n- two"])
        self.assertTrue(any(item.startswith("```js") for item in frozen))
        self.assertIn("![cover](a.png)", frozen)
        self.assertEqual(article_translate.detect_language(SOURCE), "en")
        self.assertEqual(article_translate.suggested_target(SOURCE), "zh")
        self.assertEqual(article_translate.suggested_target("这是一篇已经写成中文的笔记，足够判断语言。"), "en")

    def test_parser_accepts_markers_and_a_single_plain_reply(self):
        parsed = article_translate.parse_translation("@@BLOCK-0@@\n春天\n\n@@BLOCK-1@@\n世界", [0, 1])
        self.assertEqual(parsed, {0: "春天", 1: "世界"})
        self.assertEqual(article_translate.parse_translation("```markdown\n春天\n```", [0]), {0: "春天"})
        self.assertEqual(article_translate.parse_translation("没有标记", [0, 1]), {})
        blocks = article_translate.split_blocks(SOURCE)
        parts = [None, "你好。", None]
        assembled = article_translate.assemble(blocks, ["标题", "你好。", "- 一\n- 二"])
        self.assertIn("console.log(1)", assembled)
        self.assertIn("![cover](a.png)", assembled)
        self.assertIn("你好。", assembled)
        partial = article_translate.assemble(blocks, parts)
        self.assertIn("# Spring", partial)
        self.assertIn("- one", partial)

    def test_job_caches_translation_and_skips_finished_text(self):
        seen = []

        async def translator(target_lang, batch_text, cancel_event, attempt):
            seen.append(batch_text)
            self.assertNotIn("console.log", batch_text)
            self.assertIn("Hello world.", batch_text)
            return "@@BLOCK-0@@\n春\n\n@@BLOCK-1@@\n世界\n\n@@BLOCK-2@@\n- 一\n- 二", "test-model"

        async def scenario():
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "note.md").write_text(SOURCE, encoding="utf-8")
                with patch("services.article.ARTICLE_DIR", root):
                    job = await article_translate.start_translation("note.md", "zh", True, translator)
                    await _wait(job["path"])
                    saved = article_translate.snapshot("note.md")
                    self.assertEqual(saved["status"], "ready")
                    self.assertIn("世界", saved["content"])
                    self.assertIn("console.log(1)", saved["content"])
                    calls = len(seen)
                    again = await article_translate.start_translation("note.md", "zh", True, translator)
                    self.assertEqual(again["state"], "done")
                    self.assertEqual(len(seen), calls)
                    forced = await article_translate.start_translation("note.md", "zh", True, translator, force=True)
                    self.assertEqual(forced["state"], "running")
                    await _wait(forced["path"])
                    self.assertGreater(len(seen), calls)
                    article.delete_library_article("note.md")
                    self.assertEqual(list((root / "translations").glob("*.json")), [])

        asyncio.run(scenario())

    def test_second_article_waits_and_library_ignores_cache_files(self):
        release = asyncio.Event()

        async def translator(target_lang, batch_text, cancel_event, attempt):
            await release.wait()
            return "@@BLOCK-0@@\n好", "test-model"

        async def scenario():
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "one.md").write_text("Hello from the first note.", encoding="utf-8")
                (root / "two.md").write_text("Hello from the second note.", encoding="utf-8")
                hidden = root / "translations"
                hidden.mkdir()
                (hidden / "secret.md").write_text("只有缓存目录里有猕猴桃。", encoding="utf-8")
                with patch("services.article.ARTICLE_DIR", root):
                    listed = article.list_library_articles()
                    self.assertEqual(sorted(item["path"] for item in listed), ["one.md", "two.md"])
                    self.assertEqual(article.search_library_articles("猕猴桃"), [])
                    first = await article_translate.start_translation("one.md", None, True, translator)
                    self.assertEqual(first["targetLang"], "zh")
                    with self.assertRaises(article_translate.TranslationError) as raised:
                        await article_translate.start_translation("two.md", "zh", True, translator)
                    self.assertEqual(raised.exception.status_code, 409)
                    release.set()
                    await _wait("one.md")
                    self.assertEqual(article_translate.snapshot("one.md")["status"], "ready")

        asyncio.run(scenario())

    def test_translation_calls_local_grok_text(self):
        self.assertEqual(text_from_stdout('{"text":"@@BLOCK-0@@\\n你好"}'), "@@BLOCK-0@@\n你好")

        async def scenario():
            seen = {}

            async def fake_complete(system, user, cancel_event):
                seen["system"] = system
                seen["user"] = user
                return "@@BLOCK-0@@\n你好", "grok-4.7"

            with patch("services.rss_grok_cli.complete_text", fake_complete):
                text, model = await article_translate._default_translator("zh", "@@BLOCK-0@@\nHello", asyncio.Event(), 1)
            self.assertEqual(text, "@@BLOCK-0@@\n你好")
            self.assertEqual(model, "grok-4.7")
            self.assertIn("简体中文", seen["system"])
            self.assertIn("Hello", seen["user"])

        asyncio.run(scenario())

    def test_refuses_without_consent(self):
        async def scenario():
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "note.md").write_text("Hello there, this is long enough.", encoding="utf-8")
                with patch("services.article.ARTICLE_DIR", root):
                    with self.assertRaises(article_translate.TranslationError):
                        await article_translate.start_translation("note.md", "zh", False, None)

        asyncio.run(scenario())


async def _wait(path: str):
    for _ in range(50):
        job = article_translate._jobs.get(path)
        if job and job["state"] != "running":
            if job["state"] != "done":
                raise AssertionError(job["error"] or job["state"])
            return
        await asyncio.sleep(0.01)
    raise AssertionError("translation job did not finish")


if __name__ == "__main__":
    unittest.main()
