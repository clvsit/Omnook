"""Register QuestDay /api/v1 routes onto an existing FastAPI app."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import Body, FastAPI, Header, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict

from .config import Settings, get_settings
from .models import (
    AppState,
    DailyReview,
    DailyReviewDraft,
    EventType,
    FocusRequest,
    PenaltyEvaluateRequest,
    PenaltyEvaluateResult,
    PenaltyStatus,
    PenaltyUpdate,
    ProfileUpdate,
    RewardDraft,
    RewardUpdate,
    TaskDraft,
    TaskStatus,
    TaskType,
    TaskUpdate,
)
from .repository import FileRepository
from .services import DomainError, QuestService
from .transfer import prepare_import


class ResetRequest(BaseModel):
    model_config = ConfigDict(alias_generator=lambda value: value, extra="forbid")
    confirmation: str


def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def register_quest_routes(app: FastAPI, settings: Settings | None = None) -> QuestService:
    config = settings or get_settings()
    repo = FileRepository(config.data_dir, config.backup_limit)
    service = QuestService(repo)
    app.state.quest_settings = config
    app.state.quest_repository = repo
    app.state.quest_service = service

    @app.exception_handler(DomainError)
    async def handle_domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(exc.code, exc.message, exc.details),
        )

    @app.get("/health", tags=["system"])
    @app.get("/api/v1/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "questday"}

    @app.get("/api/v1/bootstrap", tags=["dashboard"])
    def bootstrap():
        return service.bootstrap()

    @app.get("/api/v1/dashboard", tags=["dashboard"])
    def dashboard(target_date: date | None = Query(default=None, alias="date")):
        return service.dashboard(target_date)

    @app.get("/api/v1/tasks", tags=["tasks"])
    def list_tasks(
        task_type: TaskType | None = Query(default=None, alias="type"),
        status: TaskStatus | None = None,
        search: str | None = None,
    ):
        return service.list_tasks(task_type=task_type, status=status, search=search)

    @app.post("/api/v1/tasks", status_code=201, tags=["tasks"])
    def create_task(draft: TaskDraft):
        return service.create_task(draft)

    @app.get("/api/v1/tasks/{task_id}", tags=["tasks"])
    def get_task(task_id: str):
        return service.get_task(task_id)

    @app.patch("/api/v1/tasks/{task_id}", tags=["tasks"])
    def update_task(task_id: str, update: TaskUpdate):
        return service.update_task(task_id, update)

    @app.post("/api/v1/tasks/{task_id}/archive", tags=["tasks"])
    def archive_task(task_id: str):
        return service.archive_task(task_id)

    @app.delete("/api/v1/tasks/{task_id}", status_code=204, tags=["tasks"])
    def delete_task(task_id: str) -> Response:
        service.delete_task(task_id)
        return Response(status_code=204)

    @app.post("/api/v1/tasks/{task_id}/check-ins", tags=["tasks"])
    def check_in_task(
        task_id: str,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        return service.check_in(task_id, idempotency_key)

    @app.delete("/api/v1/tasks/{task_id}/check-ins/{event_id}", tags=["tasks"])
    def undo_check_in(task_id: str, event_id: str):
        return service.undo_check_in(task_id, event_id)

    @app.put("/api/v1/focus/{target_date}", tags=["tasks"])
    def set_focus(target_date: date, payload: FocusRequest):
        return service.set_focus(target_date, payload.task_ids)

    @app.get("/api/v1/rewards", tags=["rewards"])
    def list_rewards(include_archived: bool = Query(default=False, alias="includeArchived")):
        return service.list_rewards(include_archived)

    @app.post("/api/v1/rewards", status_code=201, tags=["rewards"])
    def create_reward(draft: RewardDraft):
        return service.create_reward(draft)

    @app.patch("/api/v1/rewards/{reward_id}", tags=["rewards"])
    def update_reward(reward_id: str, update: RewardUpdate):
        return service.update_reward(reward_id, update.model_dump(exclude_unset=True))

    @app.post("/api/v1/rewards/{reward_id}/archive", tags=["rewards"])
    def archive_reward(reward_id: str):
        return service.archive_reward(reward_id)

    @app.post("/api/v1/rewards/{reward_id}/redemptions", tags=["rewards"])
    def redeem_reward(
        reward_id: str,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        return service.redeem_reward(reward_id, idempotency_key)

    @app.get("/api/v1/redemptions", tags=["rewards"])
    def list_redemptions():
        return [
            event
            for event in repo.load().events
            if event.type == EventType.REWARD_REDEEMED
        ]

    @app.get("/api/v1/penalties", tags=["penalties"])
    def list_penalties():
        return repo.load().penalties

    @app.patch("/api/v1/penalties/{penalty_id}", tags=["penalties"])
    def update_penalty(penalty_id: str, update: PenaltyUpdate):
        return service.update_penalty(penalty_id, update)

    @app.post("/api/v1/penalties/evaluate", tags=["penalties"])
    def evaluate_penalties(payload: PenaltyEvaluateRequest | None = Body(default=None)):
        created = service.evaluate_penalties(payload.as_of if payload else None)
        return PenaltyEvaluateResult(created=created)

    @app.get("/api/v1/penalty-records", tags=["penalties"])
    def list_penalty_records(status: PenaltyStatus | None = None):
        records = repo.load().penalty_records
        return records if status is None else [record for record in records if record.status == status]

    @app.post("/api/v1/penalty-records/{record_id}/complete", tags=["penalties"])
    def complete_penalty(record_id: str):
        return service.complete_penalty(record_id)

    @app.get("/api/v1/events", tags=["history"])
    def list_events(
        from_date: date | None = Query(default=None, alias="from"),
        to_date: date | None = Query(default=None, alias="to"),
        event_type: EventType | None = Query(default=None, alias="type"),
        entity_id: str | None = Query(default=None, alias="entityId"),
        limit: int = Query(default=200, ge=1, le=2_000),
    ):
        events = repo.load().events
        if from_date:
            events = [event for event in events if event.local_date >= from_date]
        if to_date:
            events = [event for event in events if event.local_date <= to_date]
        if event_type:
            events = [event for event in events if event.type == event_type]
        if entity_id:
            events = [event for event in events if event.entity_id == entity_id]
        return sorted(events, key=lambda item: item.occurred_at, reverse=True)[:limit]

    @app.get("/api/v1/stats", tags=["history"])
    def stats(range_value: Literal["7d", "30d", "90d"] = Query(default="7d", alias="range")):
        return service.stats(int(range_value.removesuffix("d")))

    @app.get("/api/v1/reviews/{review_date}", tags=["reviews"])
    def get_review(review_date: date):
        review = repo.load().reviews.get(review_date.isoformat())
        return review or DailyReview(date=review_date)

    @app.put("/api/v1/reviews/{review_date}", tags=["reviews"])
    def save_review(review_date: date, draft: DailyReviewDraft):
        return service.save_review(review_date, draft)

    @app.post("/api/v1/ai/context/rebuild", response_class=PlainTextResponse, tags=["ai"])
    def rebuild_ai_context() -> str:
        return service.build_ai_context()

    @app.get("/api/v1/ai/context", response_class=PlainTextResponse, tags=["ai"])
    def get_ai_context() -> str:
        return repo.read_ai_context() or service.build_ai_context()

    @app.patch("/api/v1/profile", tags=["settings"])
    def update_profile(update: ProfileUpdate):
        def operation(state: AppState):
            state.player.nickname = update.nickname
            state.settings.nickname = update.nickname
            return state.player, []

        return repo.mutate(operation)

    @app.get("/api/v1/data/info", tags=["data"])
    def data_info():
        return repo.info()

    @app.get("/api/v1/data/export", tags=["data"])
    def export_data():
        return FileResponse(
            repo.state_path,
            media_type="application/json",
            filename="questday-export.json",
        )

    def imported_state(payload: Any) -> AppState:
        try:
            return prepare_import(payload)
        except ValueError as exc:
            raise DomainError("INVALID_IMPORT", str(exc), 400) from exc

    @app.post("/api/v1/data/import/validate", tags=["data"])
    def validate_import(payload: Any = Body(...)):
        state = imported_state(payload)
        return {
            "valid": True,
            "schemaVersion": state.schema_version,
            "tasks": len(state.tasks),
            "events": len(state.events),
        }

    @app.post("/api/v1/data/import", tags=["data"])
    def import_data(payload: Any = Body(...)):
        return repo.replace(imported_state(payload), create_backup=True)

    @app.post("/api/v1/data/backups", status_code=201, tags=["data"])
    def create_backup():
        path = repo.create_backup()
        return {"created": True, "filename": path.name}

    @app.post("/api/v1/data/reset", tags=["data"])
    def reset_data(payload: ResetRequest):
        if payload.confirmation != "重置 QuestDay":
            raise DomainError("CONFIRMATION_REQUIRED", "确认短语不正确。", 400)
        return repo.reset()

    return service
