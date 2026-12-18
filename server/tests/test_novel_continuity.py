from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from novel.continuity import build_messages, compress_character, validate_mode
from novel.prompts import CHAPTER_SYSTEM
from novel.repository import NovelError
from novel.text import count_chars


def _project(**kwargs):
    data = {
        "title": "夜航船",
        "genre": "都市奇幻",
        "language": "zh-CN",
        "style_notes": None,
        "world_notes": None,
    }
    data.update(kwargs)
    return SimpleNamespace(**data)


def _chapter(**kwargs):
    data = {"id": "c2", "title": "第一张票"}
    data.update(kwargs)
    return SimpleNamespace(**data)


def _chapter_row(**kwargs):
    data = {"status": "empty", "summary": None, "order_index": 0, "char_count": 0, "id": "c0"}
    data.update(kwargs)
    return SimpleNamespace(**data)


def _beat(**kwargs):
    data = {"chapterId": "c2", "title": "第一张票", "summary": "她跟着票走进一场未完成的告别。", "pov": "林晚", "orderIndex": 1}
    data.update(kwargs)
    return data


class ValidateModeTests(unittest.TestCase):
    def test_write_rejects_existing_body(self):
        with self.assertRaises(NovelError) as raised:
            validate_mode("write", "已有正文", None)
        self.assertEqual(raised.exception.status_code, 409)

    def test_continue_rejects_empty_body(self):
        with self.assertRaises(NovelError) as raised:
            validate_mode("continue", "", None)
        self.assertEqual(raised.exception.status_code, 409)

    def test_rewrite_requires_notes(self):
        with self.assertRaises(NovelError) as raised:
            validate_mode("rewrite", "旧稿", "  ")
        self.assertEqual(raised.exception.status_code, 400)


class ContinuityPackTests(unittest.TestCase):
    def test_continue_includes_assistant_prefix(self):
        body = "雾先从河面上站起来。"
        messages = build_messages(
            project=_project(),
            chapter=_chapter(),
            body=body,
            mode="continue",
            revision_notes=None,
            target_chars=3500,
            style_prompt="",
            bible={"styleNotes": "冷、短句。", "worldNotes": "渡口售票处。"},
            characters=[{"name": "林晚", "role": "售票员", "aliases": "晚姐", "goals": "查清船票", "secrets": "自己也有过期票"}],
            beats=[
                _beat(chapterId="c1", title="渡口", summary="发现过期船票。", orderIndex=0),
                _beat(),
                _beat(chapterId="c3", title="回程", summary="留下空白票。", orderIndex=2),
            ],
            chapters=[],
            previous_body="上一章结尾钩子" * 10,
        )
        roles = [item["role"] for item in messages]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])
        self.assertEqual(messages[0]["content"], CHAPTER_SYSTEM)
        self.assertEqual(messages[2]["content"], body)
        self.assertIn("只从断点往后写", messages[3]["content"])
        self.assertIn("不要重复已有段落", messages[3]["content"])
        self.assertIn("林晚", messages[1]["content"])
        self.assertIn("本章大纲", messages[1]["content"])
        self.assertIn("上一章大纲", messages[1]["content"])
        self.assertIn("下一章大纲", messages[1]["content"])
        self.assertNotIn("不得剧透", messages[2]["content"])

    def test_write_has_no_assistant_prefix(self):
        messages = build_messages(
            project=_project(),
            chapter=_chapter(),
            body="",
            mode="write",
            revision_notes=None,
            target_chars=1200,
            style_prompt="",
            bible={"styleNotes": "", "worldNotes": ""},
            characters=[],
            beats=[_beat()],
            chapters=[],
            previous_body="",
        )
        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertIn("从本章开头写", messages[1]["content"])
        self.assertNotIn("只从断点往后写", messages[1]["content"])

    def test_rewrite_does_not_inject_old_body(self):
        old = "这是要被丢掉的旧稿全文。"
        messages = build_messages(
            project=_project(),
            chapter=_chapter(),
            body=old,
            mode="rewrite",
            revision_notes="把雨改成雾。",
            target_chars=800,
            style_prompt="",
            bible={"styleNotes": "", "worldNotes": ""},
            characters=[],
            beats=[_beat()],
            chapters=[],
            previous_body="",
        )
        blob = "\n".join(item["content"] for item in messages)
        self.assertNotIn(old, blob)
        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertIn("把雨改成雾", messages[1]["content"])
        self.assertIn("请重写", messages[1]["content"])

    def test_budget_keeps_last_three_summaries(self):
        chapters = [
            _chapter_row(id=f"c{i}", status="accepted", summary=f"第{i}章已发生事实摘要。", order_index=i)
            for i in range(6)
        ]
        world = "世界观" * 800
        messages = build_messages(
            project=_project(),
            chapter=_chapter(id="c6", title="新章"),
            body="",
            mode="write",
            revision_notes=None,
            target_chars=800,
            style_prompt="文风指令" * 200,
            bible={"styleNotes": "冷", "worldNotes": world},
            characters=[{"name": "林晚", "role": "售票员", "goals": "查票", "secrets": "过期票"}],
            beats=[_beat(chapterId="c6", title="新章", summary="继续夜航。", orderIndex=6)],
            chapters=chapters,
            previous_body="上一章结尾" * 80,
            budget=900,
        )
        user = messages[1]["content"]
        self.assertIn("第3章已发生事实摘要", user)
        self.assertIn("第4章已发生事实摘要", user)
        self.assertIn("第5章已发生事实摘要", user)
        self.assertNotIn("第0章已发生事实摘要", user)
        self.assertNotIn("第1章已发生事实摘要", user)
        self.assertNotIn("第2章已发生事实摘要", user)
        self.assertLessEqual(count_chars(user), 900 + 80)
        self.assertNotIn(world, user)

    def test_second_chapter_pack_includes_first_summary(self):
        messages = build_messages(
            project=_project(),
            chapter=_chapter(id="c2", title="第一张票"),
            body="",
            mode="write",
            revision_notes=None,
            target_chars=800,
            style_prompt="",
            bible={"styleNotes": "", "worldNotes": ""},
            characters=[],
            beats=[
                _beat(chapterId="c1", title="渡口", summary="发现船票。", orderIndex=0),
                _beat(chapterId="c2", title="第一张票", summary="走进告别。", orderIndex=1),
            ],
            chapters=[
                _chapter_row(
                    id="c1",
                    status="accepted",
                    summary="林晚收下过期船票，渡口的灯灭了一盏。",
                    order_index=0,
                ),
                _chapter_row(id="c2", status="empty", summary=None, order_index=1),
            ],
            previous_body="灯灭了一盏。",
        )
        user = messages[1]["content"]
        self.assertIn("林晚收下过期船票", user)
        self.assertIn("已发生事实", user)
        self.assertIn("上一章结尾", user)

    def test_compress_character_stays_short(self):
        card = compress_character(
            {
                "name": "林晚",
                "aliases": "晚姐",
                "role": "售票员",
                "goals": "查清每一张过期船票的来历" * 8,
                "secrets": "自己口袋里也有一张过期票" * 8,
            }
        )
        self.assertIn("林晚", card)
        self.assertLessEqual(count_chars(card), 200)


if __name__ == "__main__":
    unittest.main()
