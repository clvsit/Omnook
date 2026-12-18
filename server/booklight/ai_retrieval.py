import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from .models import Chapter, Paragraph

_WORD = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+(?:[-_][a-z0-9]+)*")
_HAN = re.compile(r"[\u3400-\u9fff]")
_QUOTED = re.compile(r"[“「『《]([^”」』》\n]{2,40})[”」』》]")
_ALIAS_LABEL = r"(?:本名|原名|曾用名|又名|又称|亦称|简称|字|号)"
_PAREN_ALIASES = re.compile(r"(?:^|[\s,、;。:])([\u3400-\u9fff]{2,12})\s*\(([^()\n]{2,80})\)")
_ALIAS_VALUE = re.compile(rf"(?:^|[，,、；;])\s*{_ALIAS_LABEL}\s*:?\s*([\u3400-\u9fff]{{2,12}})(?=\s*(?:[，,、；;]|$))")
_QUOTED_ALIAS = re.compile(rf"{_QUOTED.pattern}\s*{_ALIAS_LABEL}\s*{_QUOTED.pattern}")
_STOP_TERMS = {"什么", "为什么", "如何", "怎么", "哪些", "本章", "这章", "这段", "前文", "全书", "概括", "梳理", "观点"}
_QUESTION_WORDS = re.compile("|".join(sorted(_STOP_TERMS, key=lambda term: (-len(term), term))))


@dataclass(frozen=True)
class Passage:
    paragraph: Paragraph
    chapter: Chapter
    focus: str = ""


@dataclass(frozen=True)
class Evidence:
    paragraph_id: str
    chapter_id: str
    chapter_title: str
    text: str


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def _terms(text: str) -> set[str]:
    terms = set()
    for word in _WORD.findall(text):
        if _HAN.match(word):
            terms.update(word[index:index + size] for size in (2, 3, 4) for index in range(len(word) - size + 1))
        elif len(word) >= 2:
            terms.add(word)
    return terms


def _explicit_aliases(text: str):
    for name, parenthetical in _PAREN_ALIASES.findall(text):
        aliases = _ALIAS_VALUE.findall(parenthetical)
        if aliases:
            yield (name, *aliases)
    yield from _QUOTED_ALIAS.findall(text)


def rank_passages(passages: list[Passage], question: str, chapter_id: str | None) -> list[Passage]:
    normalized_question = _normalize(question)
    texts = [_normalize(item.paragraph.content) for item in passages]
    phrases = set(_QUOTED.findall(normalized_question))
    for text in texts:
        for names in _explicit_aliases(text):
            if any(name in normalized_question for name in names):
                phrases.update(names)

    terms = _terms(_QUESTION_WORDS.sub(" ", normalized_question))
    term_matches = [_terms(text) & terms for text in texts]
    frequencies = Counter(term for matches in term_matches for term in matches)
    weights = {
        term: (len(term) - 1) * math.log1p(len(texts) / frequency)
        for term, frequency in frequencies.items()
    }
    ranked = []
    for item, text, matches in zip(passages, texts, term_matches):
        phrase_matches = [phrase for phrase in sorted(phrases) if phrase in text]
        if not matches and not phrase_matches:
            continue
        score = sum(weights[term] for term in sorted(matches))
        score += sum(6 + len(phrase) for phrase in phrase_matches)
        if item.chapter.id == chapter_id:
            score += 1
        focus = max(phrase_matches, key=len) if phrase_matches else max(sorted(matches), key=weights.get)
        ranked.append((score, Passage(item.paragraph, item.chapter, focus)))
    ranked.sort(key=lambda entry: -entry[0])
    return [item for _, item in ranked]


def pack_evidence(passages: list[Passage], limit_chars: int, limit_count: int) -> list[Evidence]:
    unique = {}
    for item in passages:
        unique.setdefault(item.paragraph.id, item)
    chosen = list(unique.values())[:limit_count]
    if not chosen or limit_chars <= 0:
        return []
    excerpt_size = max(1200, limit_chars // len(chosen))
    remaining = limit_chars
    evidence = []
    for item in chosen:
        if not remaining:
            break
        text = item.paragraph.content
        size = min(excerpt_size, remaining)
        match = re.search(re.escape(item.focus), text, re.IGNORECASE) if item.focus else None
        start = 0
        if match and len(text) > size:
            start = max(0, min(match.start() - max(0, size - len(match[0])) // 2, len(text) - size))
        excerpt = text[start:start + size]
        evidence.append(Evidence(item.paragraph.id, item.chapter.id, item.chapter.title, excerpt))
        remaining -= len(excerpt)
    return evidence
