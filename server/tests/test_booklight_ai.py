from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from booklight.ai import is_chapter_local_question
from booklight.ai_retrieval import Passage, pack_evidence, rank_passages


class ChapterQuestionTests(unittest.TestCase):
    def test_summary_buttons_are_chapter_local(self):
        self.assertTrue(is_chapter_local_question("概括本章"))
        self.assertTrue(is_chapter_local_question("梳理核心观点"))
        self.assertTrue(is_chapter_local_question("这一章在讲什么"))

    def test_book_wide_questions_are_not_local(self):
        self.assertFalse(is_chapter_local_question("概括这本书"))
        self.assertFalse(is_chapter_local_question("这段和前文有什么联系？"))

    def test_chinese_terms_and_book_aliases_surface_relevant_passages(self):
        chapter = SimpleNamespace(id="chapter", title="明史")
        passages = [
            Passage(SimpleNamespace(id=paragraph_id, content=text), chapter)
            for paragraph_id, text in [
                ("other", "本章交代当时的政局与官制。"),
                ("alias", "太岳主张清丈田亩，并改革赋役征收。"),
                ("definition", "张居正（字叔大，号太岳）主持当时的改革。"),
                ("term", "一条鞭法归并赋役，并将多项征收折银。"),
            ]
        ]
        ranked = rank_passages(passages, "张居正为什么推行一条鞭法？", chapter.id)
        self.assertEqual({item.paragraph.id for item in ranked}, {"alias", "definition", "term"})

    def test_excerpt_budget_keeps_the_term_even_late_in_a_long_paragraph(self):
        chapter = SimpleNamespace(id="chapter", title="明史")
        paragraph = SimpleNamespace(id="paragraph", content="史料" * 2000 + "一条鞭法确立新的征收方式。")
        evidence = pack_evidence([Passage(paragraph, chapter, "一条鞭法")], 120, 2)
        self.assertEqual(len(evidence), 1)
        self.assertEqual(len(evidence[0].text), 120)
        self.assertIn("一条鞭法", evidence[0].text)
        self.assertTrue(paragraph.content.endswith(evidence[0].text))

if __name__ == "__main__":
    unittest.main()
