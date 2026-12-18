from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .ai_retrieval import Evidence, Passage, pack_evidence, rank_passages
from .config import get_settings
from .grok import GrokProviderError, get_grok_provider
from .models import Book, Chapter, ChatMessage, ChatSession, MessageCitation, Paragraph
from .providers import ProviderError
from .schemas_ai import AICitationResponse, AIConversationResponse, AIMessageResponse, AskBookRequest, AskBookResponse

LOCAL_LIBRARY_ID = "local"


def get_provider():
    settings = get_settings()
    if settings.ai_provider == "grok":
        return get_grok_provider()
    return None


async def provider_status() -> dict:
    provider = get_provider()
    if provider is None:
        return {"provider": get_settings().ai_provider, "available": False, "authenticated": None, "model": None, "message": "AI 功能已关闭。"}
    return await provider.status()


async def _require_book(session: AsyncSession, book_id: str) -> Book:
    book = await session.scalar(select(Book).where(Book.id == book_id, Book.library_id == LOCAL_LIBRARY_ID))
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    if book.status != "ready":
        raise HTTPException(status_code=409, detail="The book is not ready for AI reading")
    return book


def _plain(text: str | None) -> str:
    return " ".join((text or "").split())


def _usable_context_paragraph(text: str | None) -> bool:
    cleaned = _plain(text)
    return len(cleaned) >= 12 and cleaned not in {"未知", "目录"}


def is_chapter_local_question(question: str) -> bool:
    text = (question or "").strip()
    if any(token in text for token in ("全书", "整本书", "这本书", "前文", "前面几章")):
        return False
    return any(token in text for token in ("本章", "这章", "这一章", "当前章", "这一节", "本节", "概括", "梳理核心"))


def _sample_passages(passages: list[Passage], count: int) -> list[Passage]:
    if len(passages) <= count:
        return passages
    if count <= 1:
        return passages[:count]
    return [passages[index * (len(passages) - 1) // (count - 1)] for index in range(count)]


async def _retrieve_context(session: AsyncSession, book_id: str, data: AskBookRequest) -> list[Evidence]:
    settings = get_settings()
    current = await session.get(Chapter, data.chapter_id) if data.chapter_id else None
    if data.chapter_id and (current is None or current.book_id != book_id):
        raise HTTPException(status_code=404, detail="章节已变化，请重新打开阅读器")

    query = (
        select(Paragraph, Chapter)
        .join(Chapter, Chapter.id == Paragraph.chapter_id)
        .where(Paragraph.book_id == book_id)
        .order_by(Chapter.order_index, Paragraph.order_index, Paragraph.id)
    )
    chapter_local = current is not None and is_chapter_local_question(data.question)
    if chapter_local:
        query = query.where(Chapter.id == current.id)
    elif current is not None and not data.spoiler_mode:
        query = query.where(Chapter.order_index <= current.order_index)

    rows = [Passage(paragraph, chapter) for paragraph, chapter in (await session.execute(query)).all()]
    usable = [item for item in rows if _usable_context_paragraph(item.paragraph.content)] or rows
    ranked = rank_passages(usable, data.question, data.chapter_id)
    selected = [
        Passage(item.paragraph, item.chapter, data.selected_text)
        for item in rows
        if data.selected_text and item.paragraph.id == data.paragraph_id
    ]
    current_rows = [item for item in usable if item.chapter.id == data.chapter_id]
    fallback = current_rows or usable
    fallback_count = settings.ai_context_paragraphs if chapter_local else min(3, settings.ai_context_paragraphs)
    return pack_evidence(
        selected + ranked + _sample_passages(fallback, fallback_count),
        settings.ai_context_characters, settings.ai_context_paragraphs,
    )


def _prompt(book: Book, data: AskBookRequest, context: list[Evidence], history: list[ChatMessage]) -> str:
    context_text = "\n\n".join(
        f'[paragraph_id="{item.paragraph_id}" chapter="{item.chapter_title}"]\n{item.text}'
        for item in context
    )
    history_text = "\n".join(f"{'读者' if item.role == 'user' else '助手'}：{item.content}" for item in history)
    chapter_title = next((item.chapter_title for item in context if item.chapter_id == data.chapter_id), "")
    focus = f"当前章节：{chapter_title}" if chapter_title else "当前章节：未指定"
    chapter_rule = ""
    if data.chapter_id and is_chapter_local_question(data.question):
        chapter_rule = "5. 这是针对当前章节的问题，只能依据该章原文回答。\n"
    return f"""请根据以下书籍原文回答读者问题。

规则：
1. 只使用“原文资料”中的信息。
2. 在 answer 中用简体中文解释问题，明确区分原文明说的内容和你的推论。
3. 在 citations 中提供支撑解释的原文。paragraph_id 必须来自原文资料，quote 必须是对应节选中不超过 120 字的连续原文。
4. 资料不足时明确说明，避免把推论写成原文结论。
{chapter_rule}
书名：{book.title}
作者：{book.author or '未知'}
{focus}
读者选中文字：{data.selected_text or '无'}

最近对话：
{history_text or '无'}

原文资料：
{context_text or '无可用原文'}

读者问题：{data.question}
"""


async def ask_book(session: AsyncSession, book_id: str, data: AskBookRequest) -> AskBookResponse:
    provider = get_provider()
    if provider is None:
        raise HTTPException(status_code=503, detail="AI is disabled")
    book = await _require_book(session, book_id)
    chat = None
    if data.session_id:
        chat = await session.get(ChatSession, data.session_id)
        if chat is None or chat.book_id != book.id:
            raise HTTPException(status_code=404, detail="AI session not found")
        if data.chapter_id and (chat.context or {}).get("chapter_id") not in {None, data.chapter_id}:
            chat = None
    if chat is None:
        chat = ChatSession(
            book_id=book.id,
            title=data.question[:80],
            scope="chapter" if data.chapter_id else "book",
            context={"provider": provider.name, "chapter_id": data.chapter_id},
        )
        session.add(chat)
        await session.flush()
    context = await _retrieve_context(session, book_id, data)
    history = list(
        reversed(list((await session.scalars(select(ChatMessage).where(ChatMessage.session_id == chat.id).order_by(ChatMessage.created_at.desc()).limit(8))).all()))
    )
    prompt = _prompt(book, data, context, history)
    chat_id = chat.id
    thread_id = (chat.context or {}).get("thread_id")
    available = {item.paragraph_id: item for item in context}
    # Release SQLite before the slow Grok call so reading progress can still save.
    await session.commit()
    try:
        answer = await provider.generate(prompt, thread_id=thread_id)
    except (GrokProviderError, ProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    now = datetime.now(UTC)
    chat = await session.get(ChatSession, chat_id)
    if chat is None:
        raise HTTPException(status_code=404, detail="AI session not found")
    user_message = ChatMessage(session_id=chat.id, role="user", content=data.question, created_at=now)
    assistant_message = ChatMessage(session_id=chat.id, role="assistant", content=answer.answer, model=answer.model or provider.name, created_at=now + timedelta(microseconds=1))
    session.add_all([user_message, assistant_message])
    await session.flush()
    surviving = set((await session.scalars(
        select(Paragraph.id).where(Paragraph.id.in_(available), Paragraph.book_id == book_id)
    )).all()) if available else set()
    citation_models = []
    cited = set()
    for citation in answer.citations:
        item = available.get(citation.paragraph_id)
        quote = citation.quote.strip()
        if not item or item.paragraph_id not in surviving or not quote or quote not in item.text:
            continue
        quote = quote[:120]
        key = (item.paragraph_id, quote)
        if key in cited:
            continue
        cited.add(key)
        session.add(MessageCitation(
            message_id=assistant_message.id, paragraph_id=item.paragraph_id, quote=quote, sort_index=len(citation_models),
        ))
        citation_models.append(AICitationResponse(
            paragraph_id=item.paragraph_id, chapter_id=item.chapter_id, chapter_title=item.chapter_title, quote=quote,
        ))
    chat.last_message_at = now
    chat.context = {**(chat.context or {}), **({"thread_id": answer.thread_id} if answer.thread_id else {}), "provider": provider.name}
    await session.commit()
    return AskBookResponse(
        session_id=chat.id,
        user_message=AIMessageResponse(id=user_message.id, role="user", content=user_message.content, model=None, created_at=user_message.created_at),
        assistant_message=AIMessageResponse(
            id=assistant_message.id,
            role="assistant",
            content=assistant_message.content,
            model=assistant_message.model,
            created_at=assistant_message.created_at,
            citations=citation_models,
        ),
        cached=False,
    )


async def conversation(session: AsyncSession, book_id: str, session_id: str | None = None, chapter_id: str | None = None) -> AIConversationResponse:
    await _require_book(session, book_id)
    chat = None
    if session_id:
        chat = await session.get(ChatSession, session_id)
        if chat is not None and (chat.book_id != book_id or (
            chapter_id and (chat.context or {}).get("chapter_id") not in {None, chapter_id}
        )):
            chat = None
    else:
        chats = list(
            (await session.scalars(select(ChatSession).where(ChatSession.book_id == book_id).order_by(ChatSession.last_message_at.desc()))).all()
        )
        if chapter_id:
            chat = next((item for item in chats if (item.context or {}).get("chapter_id") == chapter_id), None)
        else:
            chat = chats[0] if chats else None
    if session_id and chat is None and not chapter_id:
        raise HTTPException(status_code=404, detail="AI session not found")
    if chat is None:
        return AIConversationResponse(session_id=None, book_id=book_id, chapter_id=chapter_id, messages=[])
    messages = list((await session.scalars(select(ChatMessage).where(ChatMessage.session_id == chat.id).order_by(ChatMessage.created_at))).all())
    payload = []
    for item in messages:
        citations = []
        if item.role == "assistant":
            rows = list((await session.execute(select(MessageCitation, Chapter.title, Paragraph.chapter_id).join(Paragraph, Paragraph.id == MessageCitation.paragraph_id).join(Chapter, Chapter.id == Paragraph.chapter_id).where(MessageCitation.message_id == item.id).order_by(MessageCitation.sort_index))).all())
            citations = [AICitationResponse(paragraph_id=mark.paragraph_id, chapter_id=chapter_id, chapter_title=title, quote=mark.quote) for mark, title, chapter_id in rows]
        payload.append(AIMessageResponse(id=item.id, role=item.role, content=item.content, model=item.model, created_at=item.created_at, citations=citations))
    return AIConversationResponse(session_id=chat.id, book_id=book_id, chapter_id=(chat.context or {}).get("chapter_id") or chapter_id, messages=payload)


async def clear_conversation(session: AsyncSession, book_id: str, chapter_id: str | None = None) -> None:
    await _require_book(session, book_id)
    chats = list((await session.scalars(select(ChatSession).where(ChatSession.book_id == book_id))).all())
    for chat in chats:
        if chapter_id and (chat.context or {}).get("chapter_id") not in {None, chapter_id}:
            continue
        await session.delete(chat)
    await session.commit()
