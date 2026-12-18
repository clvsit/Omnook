from collections import Counter, defaultdict

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from .epub import ParsedChapter, hash_text
from .models import Chapter, DetachedAnnotation, Highlight, Note, Paragraph, ReadingState, new_id


def _unique_positions(keys: list) -> dict:
    counts = Counter(keys)
    return {key: index for index, key in enumerate(keys) if counts[key] == 1}


def _contexts(texts: list[str]) -> list[tuple[str | None, str, str | None]]:
    padded = [None, *texts, None]
    return list(zip(padded, texts, padded[2:]))


def _match_paragraphs(old: list[Paragraph], parsed: ParsedChapter) -> dict[int, Paragraph]:
    old_texts = [item.content for item in old]
    new_texts = [text for _, text in parsed.paragraphs]
    if old_texts == new_texts:
        return dict(enumerate(old))

    matches = {}
    for old_keys, new_keys in (
        (old_texts, new_texts),
        (_contexts(old_texts), _contexts(new_texts)),
    ):
        old_positions = _unique_positions(old_keys)
        for key, index in _unique_positions(new_keys).items():
            if key in old_positions:
                matches[index] = old[old_positions[key]]
    return matches


async def _archive_annotations(
    session: AsyncSession,
    book_id: str,
    chapter_titles: dict[str, str],
    removed_chapters: set[str],
    removed_paragraphs: dict[str, Paragraph],
) -> None:
    if not removed_chapters and not removed_paragraphs:
        return

    highlights = {
        item.id: item for item in (await session.scalars(select(Highlight).where(Highlight.book_id == book_id))).all()
        if item.paragraph_id in removed_paragraphs or item.chapter_id in removed_chapters
    }
    for item in highlights.values():
        session.add(DetachedAnnotation(
            id=item.id, book_id=book_id, chapter_title=chapter_titles.get(item.chapter_id),
            excerpt=item.selected_text, highlight_color=item.color,
        ))

    notes = (await session.scalars(select(Note).where(Note.book_id == book_id))).all()
    for item in notes:
        paragraph = removed_paragraphs.get(item.paragraph_id)
        highlight = highlights.get(item.highlight_id)
        if paragraph is None and highlight is None and item.chapter_id not in removed_chapters:
            continue
        chapter_id = item.chapter_id or (paragraph.chapter_id if paragraph else None)
        session.add(DetachedAnnotation(
            book_id=book_id, note_id=item.id, chapter_title=chapter_titles.get(chapter_id),
            excerpt=highlight.selected_text if highlight else paragraph.content[:240] if paragraph else None,
            highlight_color=highlight.color if highlight else None,
        ))
        item.chapter_id = item.paragraph_id = item.highlight_id = None

    state = await session.get(ReadingState, book_id)
    if state and (state.chapter_id in removed_chapters or state.paragraph_id in removed_paragraphs):
        state.paragraph_id = None
        if state.chapter_id in removed_chapters:
            state.chapter_id = None
            state.scroll_offset = 0
            state.locator = {}


async def replace_epub_content(session: AsyncSession, book_id: str, parsed: list[ParsedChapter]) -> None:
    chapters = {
        item.id: item for item in (await session.scalars(select(Chapter).where(Chapter.book_id == book_id))).all()
    }
    chapter_titles = {item.id: item.title for item in chapters.values()}
    old_paragraphs = (await session.scalars(
        select(Paragraph).where(Paragraph.book_id == book_id).order_by(Paragraph.order_index, Paragraph.id)
    )).all()
    by_chapter = defaultdict(list)
    for item in old_paragraphs:
        by_chapter[item.chapter_id].append(item)

    old_chapters = list(chapters.values())
    unique_paths = _unique_positions([item.source_locator for item in old_chapters])
    new_paths = Counter(item.href for item in parsed)
    kept_chapters = set()
    kept_paragraphs = set()
    for index, parsed_chapter in enumerate(parsed):
        path = parsed_chapter.href
        if path and new_paths[path] == 1 and path in unique_paths:
            chapter = old_chapters[unique_paths[path]]
            kept_chapters.add(chapter.id)
            matches = _match_paragraphs(by_chapter[chapter.id], parsed_chapter)
        else:
            chapter = Chapter(id=new_id(), book_id=book_id, source_locator=path)
            session.add(chapter)
            matches = {}
        chapter.title = parsed_chapter.title[:500]
        chapter.order_index = index

        # The chapter must exist before inserting its paragraphs.
        await session.flush()
        for order, (kind, text) in enumerate(parsed_chapter.paragraphs):
            paragraph = matches.get(order)
            if paragraph is None:
                paragraph = Paragraph(book_id=book_id, chapter_id=chapter.id, content=text)
                session.add(paragraph)
            else:
                kept_paragraphs.add(paragraph.id)
            paragraph.content_hash = hash_text(text)
            paragraph.order_index = order
            paragraph.kind = kind

    removed_chapters = chapters.keys() - kept_chapters
    removed_paragraphs = {item.id: item for item in old_paragraphs if item.id not in kept_paragraphs}
    await _archive_annotations(session, book_id, chapter_titles, removed_chapters, removed_paragraphs)
    await session.flush()

    for model, removed in ((Paragraph, removed_paragraphs), (Chapter, removed_chapters)):
        ids = list(removed)
        for index in range(0, len(ids), 500):
            await session.execute(delete(model).where(model.id.in_(ids[index:index + 500])))
