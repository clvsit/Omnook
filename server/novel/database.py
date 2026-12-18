"""Async SQLite engine for Novel Studio (WAL, like Booklight)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from datetime import UTC, datetime

from sqlalchemy import case, event, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import NOVEL_DIR, database_url
from .models import Base, Chapter, GenerationJob

engine = None
session_factory = None


def _bind_pragma(sync_engine) -> None:
    @event.listens_for(sync_engine, "connect")
    def configure_sqlite(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=8000")
        cursor.close()


def reset_engine() -> None:
    global engine, session_factory
    engine = None
    session_factory = None


def get_engine():
    global engine, session_factory
    if engine is None:
        NOVEL_DIR.mkdir(parents=True, exist_ok=True)
        engine = create_async_engine(
            database_url(),
            echo=False,
            pool_pre_ping=True,
            connect_args={"timeout": 30},
        )
        _bind_pragma(engine.sync_engine)
        session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return engine


def get_session_factory():
    get_engine()
    return session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def initialize_database() -> None:
    bind = get_engine()
    async with bind.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def recover_orphans(
    *,
    skip_chapter_ids: Iterable[str] | None = None,
    skip_job_ids: Iterable[str] | None = None,
) -> int:
    """Flip leftover generating/running rows after a process kill. Safe on an empty DB."""
    factory = get_session_factory()
    now = datetime.now(UTC)
    skip_chapters = [item for item in (skip_chapter_ids or []) if item]
    skip_jobs = [item for item in (skip_job_ids or []) if item]
    async with factory() as session:
        chapter_stmt = update(Chapter).where(Chapter.status == "generating")
        if skip_chapters:
            chapter_stmt = chapter_stmt.where(Chapter.id.not_in(skip_chapters))
        chapter_stmt = chapter_stmt.values(status=case((Chapter.char_count > 0, "draft"), else_="empty"))
        chapters = await session.execute(chapter_stmt)
        job_stmt = update(GenerationJob).where(GenerationJob.status.in_(("running", "queued")))
        if skip_jobs:
            job_stmt = job_stmt.where(GenerationJob.id.not_in(skip_jobs))
        job_stmt = job_stmt.values(status="cancelled", finished_at=now, finish_reason="cancelled")
        jobs = await session.execute(job_stmt)
        await session.commit()
        return int(chapters.rowcount or 0) + int(jobs.rowcount or 0)


async def close_database() -> None:
    global engine, session_factory
    if engine is not None:
        await engine.dispose()
    engine = None
    session_factory = None
