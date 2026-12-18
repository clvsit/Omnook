from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(word.capitalize() for word in rest)


class APIModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
        extra="forbid",
    )


class TaskType(StrEnum):
    DAILY = "daily"
    TODO = "todo"
    HABIT = "habit"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


DIFFICULTY_DEFAULT_REWARDS: dict[Difficulty, tuple[int, int]] = {
    Difficulty.EASY: (10, 5),
    Difficulty.MEDIUM: (20, 10),
    Difficulty.HARD: (35, 18),
}


class TaskStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class PenaltyStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"


class SettingsModel(APIModel):
    nickname: str = Field(default="冒险者", min_length=1, max_length=30)
    timezone: str = "Asia/Shanghai"
    theme: str = "questday"


class Player(APIModel):
    nickname: str = "冒险者"
    total_xp: int = Field(default=0, ge=0)
    coins: int = Field(default=0, ge=0)
    current_streak: int = Field(default=0, ge=0)
    longest_streak: int = Field(default=0, ge=0)
    last_active_date: date | None = None


class TaskDraft(APIModel):
    title: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=1000)
    type: TaskType
    difficulty: Difficulty = Difficulty.MEDIUM
    xp: int | None = Field(default=None, ge=0, le=99_999)
    coins: int | None = Field(default=None, ge=0, le=99_999)
    planned_date: date | None = None
    due_date: date | None = None
    weekdays: list[int] = Field(default_factory=list)
    target_count: int = Field(default=1, ge=1, le=99)
    penalty_enabled: bool = False
    penalty_id: str | None = None

    @field_validator("weekdays")
    @classmethod
    def validate_weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("weekdays must contain values from 1 to 7")
        return sorted(set(value))

    @model_validator(mode="after")
    def validate_schedule(self) -> TaskDraft:
        if self.type == TaskType.DAILY and not self.weekdays:
            raise ValueError("daily tasks require at least one weekday")
        default_xp, default_coins = DIFFICULTY_DEFAULT_REWARDS[self.difficulty]
        if self.xp is None:
            self.xp = default_xp
        if self.coins is None:
            self.coins = default_coins
        return self


class RewardUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    icon: str | None = Field(default=None, min_length=1, max_length=20)
    cost: int | None = Field(default=None, ge=1, le=99_999)


class TaskUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    note: str | None = Field(default=None, max_length=1000)
    type: TaskType | None = None
    difficulty: Difficulty | None = None
    xp: int | None = Field(default=None, ge=0, le=99_999)
    coins: int | None = Field(default=None, ge=0, le=99_999)
    planned_date: date | None = None
    due_date: date | None = None
    weekdays: list[int] | None = None
    target_count: int | None = Field(default=None, ge=1, le=99)
    penalty_enabled: bool | None = None
    penalty_id: str | None = None


class QuestTask(TaskDraft):
    id: str = Field(default_factory=lambda: str(uuid4()))
    status: TaskStatus = TaskStatus.ACTIVE
    focus_date: date | None = None
    check_ins: list[datetime] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    updated_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    archived_at: datetime | None = None


class RewardDraft(APIModel):
    title: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=300)
    icon: str = Field(default="🎁", min_length=1, max_length=20)
    cost: int = Field(ge=1, le=99_999)


class Reward(RewardDraft):
    id: str = Field(default_factory=lambda: str(uuid4()))
    archived: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    updated_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())


class PenaltyUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    icon: str | None = Field(default=None, min_length=1, max_length=20)
    enabled: bool | None = None


class Penalty(APIModel):
    id: str
    title: str
    description: str
    icon: str
    enabled: bool = True


class PenaltyRecord(APIModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    task_id: str
    task_title: str
    penalty_id: str
    penalty_title: str
    penalty_icon: str
    reason: str
    source_date: date
    assigned_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    status: PenaltyStatus = PenaltyStatus.PENDING
    completed_at: datetime | None = None


class EventType(StrEnum):
    TASK_COMPLETED = "task_completed"
    TASK_UNCOMPLETED = "task_uncompleted"
    HABIT_CHECKED = "habit_checked"
    REWARD_REDEEMED = "reward_redeemed"
    PENALTY_ASSIGNED = "penalty_assigned"
    PENALTY_COMPLETED = "penalty_completed"
    REWARD_ADJUSTMENT = "reward_adjustment"


class ActivityEvent(APIModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: EventType
    entity_id: str
    title: str
    detail: str = ""
    xp_delta: int = 0
    coin_delta: int = 0
    occurred_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    local_date: date
    metadata: dict[str, Any] = Field(default_factory=dict)


class DailyReviewDraft(APIModel):
    wins: str = Field(default="", max_length=10_000)
    blockers: str = Field(default="", max_length=10_000)
    tomorrow_focus: str = Field(default="", max_length=10_000)
    notes: str = Field(default="", max_length=50_000)


class DailyReview(DailyReviewDraft):
    date: date
    updated_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())


class AppState(APIModel):
    schema_version: int = 1
    updated_at: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    settings: SettingsModel = Field(default_factory=SettingsModel)
    player: Player = Field(default_factory=Player)
    tasks: list[QuestTask] = Field(default_factory=list)
    rewards: list[Reward] = Field(default_factory=list)
    penalties: list[Penalty] = Field(default_factory=list)
    penalty_records: list[PenaltyRecord] = Field(default_factory=list)
    events: list[ActivityEvent] = Field(default_factory=list)
    reviews: dict[str, DailyReview] = Field(default_factory=dict)
    idempotency_keys: dict[str, str] = Field(default_factory=dict)


class CheckInResult(APIModel):
    event: ActivityEvent
    xp_awarded: int
    coins_awarded: int
    leveled_up: bool
    player: Player


class DashboardStats(APIModel):
    completed: int
    coins: int
    rate: int


class BootstrapResponse(APIModel):
    player: Player
    tasks: list[QuestTask]
    rewards: list[Reward]
    penalties: list[Penalty]
    penalty_records: list[PenaltyRecord]
    events: list[ActivityEvent]
    reviews: dict[str, DailyReview]
    today: date
    today_stats: DashboardStats


class FocusRequest(APIModel):
    task_ids: list[str] = Field(max_length=3)


class PenaltyEvaluateRequest(APIModel):
    as_of: date | None = None


class PenaltyEvaluateResult(APIModel):
    created: list[PenaltyRecord]


class ProfileUpdate(APIModel):
    nickname: str = Field(min_length=1, max_length=30)


class ErrorDetail(APIModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(APIModel):
    error: ErrorDetail
