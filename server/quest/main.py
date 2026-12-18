"""Standalone QuestDay app factory (kept for local tests / optional solo run)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .repository import FileRepository
from .routes import register_quest_routes
from .services import QuestService


def create_app(
    settings: Settings | None = None,
    repository: FileRepository | None = None,
) -> FastAPI:
    config = settings or get_settings()
    app = FastAPI(
        title="QuestDay API",
        version="0.1.0",
        description="QuestDay 本地任务、成长、奖励与惩罚服务",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5174",
            "http://localhost:5174",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_quest_routes(app, config)
    if repository is not None:
        app.state.quest_repository = repository
        app.state.quest_service = QuestService(repository)
        # Re-bind route closures that captured service/repo from register_quest_routes
        # by replacing state only is insufficient for handlers; tests should prefer
        # Settings(data_dir=tmp_path). Keep injected state for direct access.
    return app


app = create_app()
