from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import LOCAL_LIBRARY_ID
from .models import AchievementEvent, AchievementProgress, Book, Note
from .schemas_extra import AchievementItemResponse

CATALOG = [
    ("first_book", "开卷有益", "上传第一本书", "start", "sparkles", 1, 20),
    ("note_1", "纸上留痕", "写下第一条笔记", "notes", "notebook", 1, 20),
    ("note_5", "墨迹成行", "累计 5 条笔记", "notes", "notebook", 5, 40),
]


def is_valid_note(content: str) -> bool:
    return len("".join((content or "").split())) >= 20


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.isoformat()


async def record_event(session: AsyncSession, **payload) -> bool:
    key = payload["dedupe_key"]
    exists = await session.scalar(select(AchievementEvent.id).where(AchievementEvent.dedupe_key == key))
    if exists:
        return False
    session.add(
        AchievementEvent(
            library_id=LOCAL_LIBRARY_ID,
            event_type=payload["event_type"],
            dedupe_key=key,
            book_id=payload.get("book_id"),
            source_id=payload.get("source_id"),
            payload=payload.get("payload") or {},
            local_day=str(payload.get("local_day") or ""),
        )
    )
    return True


async def _summary(session: AsyncSession, persist: bool = True) -> dict:
    books = int((await session.scalar(select(func.count(Book.id)).where(Book.library_id == LOCAL_LIBRARY_ID))) or 0)
    notes = int((await session.scalar(select(func.count(Note.id)))) or 0)
    values = {"first_book": min(books, 1), "note_1": min(notes, 1), "note_5": notes}
    rows = (
        await session.scalars(
            select(AchievementProgress).where(AchievementProgress.library_id == LOCAL_LIBRARY_ID)
        )
    ).all()
    progress_by_key = {row.achievement_key: row for row in rows}
    now = datetime.now(UTC)
    items = []
    unlocked = 0
    points = 0
    for key, name, description, category, icon, target, reward in CATALOG:
        current = values.get(key, 0)
        done = current >= target
        row = progress_by_key.get(key)
        if row is None:
            row = AchievementProgress(
                library_id=LOCAL_LIBRARY_ID,
                achievement_key=key,
                current_value=current,
                target_value=target,
                unlocked_at=now if done else None,
                seen_at=None,
            )
            session.add(row)
            progress_by_key[key] = row
        else:
            row.current_value = current
            row.target_value = target
            if done and row.unlocked_at is None:
                row.unlocked_at = now
            elif not done:
                row.unlocked_at = None
        if done:
            unlocked += 1
            points += reward
        items.append(
            AchievementItemResponse(
                key=key,
                name=name,
                description=description,
                category=category,
                icon=icon,
                points=reward,
                target=target,
                current_value=current,
                progress=min(1, current / target) if target else 1,
                unlocked=done,
                unlocked_at=_iso(row.unlocked_at) if done else None,
                seen_at=_iso(row.seen_at) if done else None,
            )
        )
    if persist:
        await session.commit()
    return {
        "items": [item.model_dump() for item in items],
        "level": "微光初绽" if points < 40 else "灯火可亲",
        "level_index": 0 if points < 40 else 1,
        "total_points": points,
        "next_level_points": 40 if points < 40 else 100,
        "unlocked_count": unlocked,
        "total_count": len(CATALOG),
        "current_streak": 0,
        "recent_unlocks": [item.model_dump() for item in items if item.unlocked][-3:],
    }


async def summary(session: AsyncSession) -> dict:
    return await _summary(session)


async def recalculate(session: AsyncSession, commit: bool = True) -> dict:
    return await _summary(session, persist=commit)


async def mark_seen(session: AsyncSession, key: str) -> dict:
    progress = await session.scalar(
        select(AchievementProgress).where(
            AchievementProgress.library_id == LOCAL_LIBRARY_ID,
            AchievementProgress.achievement_key == key,
        )
    )
    if progress is None:
        progress = AchievementProgress(library_id=LOCAL_LIBRARY_ID, achievement_key=key, seen_at=datetime.now(UTC))
        session.add(progress)
    else:
        progress.seen_at = datetime.now(UTC)
    await session.commit()
    return await summary(session)
