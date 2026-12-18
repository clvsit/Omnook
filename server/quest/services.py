from __future__ import annotations

import hashlib
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import (
    ActivityEvent,
    AppState,
    BootstrapResponse,
    CheckInResult,
    DailyReview,
    DailyReviewDraft,
    DashboardStats,
    Difficulty,
    EventType,
    Penalty,
    PenaltyRecord,
    PenaltyStatus,
    PenaltyUpdate,
    Player,
    QuestTask,
    Reward,
    RewardDraft,
    TaskDraft,
    TaskStatus,
    TaskType,
    TaskUpdate,
)
from .repository import FileRepository


DIFFICULTY_LABELS: dict[Difficulty, str] = {
    Difficulty.EASY: "轻松",
    Difficulty.MEDIUM: "普通",
    Difficulty.HARD: "困难",
}


class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def level_for(total_xp: int) -> int:
    level = 1
    remaining = total_xp
    needed = 100
    while remaining >= needed:
        remaining -= needed
        level += 1
        needed = 100 + (level - 1) * 30
    return level


class QuestService:
    def __init__(self, repository: FileRepository) -> None:
        self.repository = repository

    @staticmethod
    def _zone(state: AppState) -> ZoneInfo:
        try:
            return ZoneInfo(state.settings.timezone)
        except ZoneInfoNotFoundError:
            return UTC

    def _now(self, state: AppState) -> datetime:
        return datetime.now(self._zone(state))

    def _today(self, state: AppState) -> date:
        return self._now(state).date()

    @staticmethod
    def _find(items: Iterable[Any], identifier: str, entity: str) -> Any:
        item = next((candidate for candidate in items if candidate.id == identifier), None)
        if item is None:
            raise DomainError("NOT_FOUND", f"没有找到这个{entity}。", 404)
        return item

    def _date_of(self, timestamp: datetime, state: AppState) -> date:
        zone = self._zone(state)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=zone)
        return timestamp.astimezone(zone).date()

    def _check_in_count(self, task: QuestTask, local_date: date, state: AppState) -> int:
        return sum(self._date_of(timestamp, state) == local_date for timestamp in task.check_ins)

    def _scheduled(self, task: QuestTask, local_date: date) -> bool:
        if task.status == TaskStatus.ARCHIVED:
            return False
        if task.type == TaskType.HABIT:
            return True
        if task.type == TaskType.DAILY:
            return local_date.isoweekday() in task.weekdays
        return (
            task.status != TaskStatus.COMPLETED
            and (
                task.planned_date == local_date
                or task.focus_date == local_date
                or bool(task.due_date and task.due_date <= local_date)
            )
        )

    def _stats(self, state: AppState, target_date: date) -> DashboardStats:
        tasks = [task for task in state.tasks if self._scheduled(task, target_date)]
        planned = [task for task in tasks if task.type != TaskType.HABIT]
        finished = sum(self._check_in_count(task, target_date, state) > 0 for task in planned)
        events = [event for event in state.events if event.local_date == target_date]
        return DashboardStats(
            completed=sum(
                event.type in {EventType.TASK_COMPLETED, EventType.HABIT_CHECKED}
                for event in events
            ),
            coins=sum(max(0, event.coin_delta) for event in events),
            rate=round(finished / len(planned) * 100) if planned else 0,
        )

    def bootstrap(self) -> BootstrapResponse:
        state = self.repository.load()
        today = self._today(state)
        return BootstrapResponse(
            player=state.player,
            tasks=state.tasks,
            rewards=state.rewards,
            penalties=state.penalties,
            penalty_records=state.penalty_records,
            events=sorted(state.events, key=lambda item: item.occurred_at, reverse=True),
            reviews=state.reviews,
            today=today,
            today_stats=self._stats(state, today),
        )

    def dashboard(self, target_date: date | None = None) -> dict[str, Any]:
        state = self.repository.load()
        selected = target_date or self._today(state)
        tasks = [task for task in state.tasks if self._scheduled(task, selected)]
        return {
            "date": selected.isoformat(),
            "player": state.player.model_dump(mode="json", by_alias=True),
            "tasks": [task.model_dump(mode="json", by_alias=True) for task in tasks],
            "stats": self._stats(state, selected).model_dump(mode="json", by_alias=True),
        }

    def list_tasks(
        self,
        *,
        task_type: TaskType | None = None,
        status: TaskStatus | None = None,
        search: str | None = None,
    ) -> list[QuestTask]:
        tasks = self.repository.load().tasks
        if task_type:
            tasks = [task for task in tasks if task.type == task_type]
        if status:
            tasks = [task for task in tasks if task.status == status]
        if search:
            needle = search.casefold()
            tasks = [
                task
                for task in tasks
                if needle in task.title.casefold() or needle in task.note.casefold()
            ]
        return sorted(tasks, key=lambda item: item.created_at, reverse=True)

    def get_task(self, task_id: str) -> QuestTask:
        return self._find(self.repository.load().tasks, task_id, "任务")

    def create_task(self, draft: TaskDraft) -> QuestTask:
        def operation(state: AppState) -> tuple[QuestTask, list[ActivityEvent]]:
            now = self._now(state)
            task = QuestTask(**draft.model_dump(), created_at=now, updated_at=now)
            state.tasks.insert(0, task)
            return task, []

        return self.repository.mutate(operation)

    def update_task(self, task_id: str, update: TaskUpdate) -> QuestTask:
        changes = update.model_dump(exclude_unset=True)

        def operation(state: AppState) -> tuple[QuestTask, list[ActivityEvent]]:
            task = self._find(state.tasks, task_id, "任务")
            for field, value in changes.items():
                setattr(task, field, value)
            if task.type == TaskType.DAILY and not task.weekdays:
                raise DomainError("INVALID_SCHEDULE", "每日任务至少要选择一个执行日。")
            task.updated_at = self._now(state)
            return task, []

        return self.repository.mutate(operation)

    def archive_task(self, task_id: str) -> QuestTask:
        def operation(state: AppState) -> tuple[QuestTask, list[ActivityEvent]]:
            task = self._find(state.tasks, task_id, "任务")
            task.status = TaskStatus.ARCHIVED
            task.focus_date = None
            task.archived_at = self._now(state)
            task.updated_at = task.archived_at
            return task, []

        return self.repository.mutate(operation)

    def delete_task(self, task_id: str) -> None:
        def operation(state: AppState) -> tuple[None, list[ActivityEvent]]:
            task = self._find(state.tasks, task_id, "任务")
            if task.status != TaskStatus.ARCHIVED:
                raise DomainError("TASK_NOT_ARCHIVED", "只能永久删除已归档的任务。", 409)
            state.tasks.remove(task)
            return None, []

        self.repository.mutate(operation)

    def set_focus(self, target_date: date, task_ids: list[str]) -> list[QuestTask]:
        unique_ids = list(dict.fromkeys(task_ids))
        if len(unique_ids) > 3:
            raise DomainError("FOCUS_LIMIT", "每天最多设置三项重点任务。")

        def operation(state: AppState) -> tuple[list[QuestTask], list[ActivityEvent]]:
            selected = [self._find(state.tasks, identifier, "任务") for identifier in unique_ids]
            if any(task.status == TaskStatus.ARCHIVED for task in selected):
                raise DomainError("INVALID_FOCUS_TASK", "已归档任务不能设为今日重点。")
            for task in state.tasks:
                if task.focus_date == target_date:
                    task.focus_date = None
            for task in selected:
                task.focus_date = target_date
                task.updated_at = self._now(state)
            return selected, []

        return self.repository.mutate(operation)

    @staticmethod
    def _apply_streak(player: Player, local_date: date) -> None:
        if player.last_active_date == local_date:
            return
        player.current_streak = (
            player.current_streak + 1
            if player.last_active_date == local_date - timedelta(days=1)
            else 1
        )
        player.longest_streak = max(player.longest_streak, player.current_streak)
        player.last_active_date = local_date

    def check_in(self, task_id: str, idempotency_key: str | None = None) -> CheckInResult:
        def operation(state: AppState) -> tuple[CheckInResult, list[ActivityEvent]]:
            if idempotency_key and idempotency_key in state.idempotency_keys:
                event_id = state.idempotency_keys[idempotency_key]
                event = self._find(state.events, event_id, "完成记录")
                return (
                    CheckInResult(
                        event=event,
                        xp_awarded=event.xp_delta,
                        coins_awarded=event.coin_delta,
                        leveled_up=False,
                        player=state.player,
                    ),
                    [],
                )
            task = self._find(state.tasks, task_id, "任务")
            if task.status == TaskStatus.ARCHIVED:
                raise DomainError("TASK_ARCHIVED", "已归档任务不能打卡。", 409)
            now = self._now(state)
            local_date = now.date()
            count = self._check_in_count(task, local_date, state)
            if task.type != TaskType.HABIT and count:
                raise DomainError("ALREADY_COMPLETED", "这个任务今天已经完成。", 409)
            xp, coins = task.xp, task.coins
            difficulty_label = DIFFICULTY_LABELS[task.difficulty]
            earns_reward = task.type != TaskType.HABIT or count < task.target_count
            if not earns_reward:
                xp = coins = 0
            old_level = level_for(state.player.total_xp)
            task.check_ins.append(now)
            task.updated_at = now
            if task.type == TaskType.TODO:
                task.status = TaskStatus.COMPLETED
            state.player.total_xp += xp
            state.player.coins += coins
            self._apply_streak(state.player, local_date)
            event = ActivityEvent(
                type=(
                    EventType.HABIT_CHECKED
                    if task.type == TaskType.HABIT
                    else EventType.TASK_COMPLETED
                ),
                entity_id=task.id,
                title=task.title,
                detail=(
                    f"今日第 {count + 1} / {task.target_count} 次"
                    if task.type == TaskType.HABIT
                    else f"{difficulty_label}任务"
                ),
                xp_delta=xp,
                coin_delta=coins,
                occurred_at=now,
                local_date=local_date,
                metadata={"check_in_at": now.isoformat(), "difficulty": task.difficulty.value},
            )
            state.events.insert(0, event)
            if idempotency_key:
                state.idempotency_keys[idempotency_key] = event.id
            result = CheckInResult(
                event=event,
                xp_awarded=xp,
                coins_awarded=coins,
                leveled_up=level_for(state.player.total_xp) > old_level,
                player=state.player,
            )
            return result, [event]

        return self.repository.mutate(operation)

    def undo_check_in(self, task_id: str, event_id: str) -> ActivityEvent:
        def operation(state: AppState) -> tuple[ActivityEvent, list[ActivityEvent]]:
            task = self._find(state.tasks, task_id, "任务")
            source = self._find(state.events, event_id, "完成记录")
            if source.entity_id != task.id or source.type not in {
                EventType.TASK_COMPLETED,
                EventType.HABIT_CHECKED,
            }:
                raise DomainError("INVALID_EVENT", "这条记录不属于该任务。", 409)
            if source.metadata.get("undone"):
                raise DomainError("ALREADY_UNDONE", "这次完成已经撤销。", 409)
            check_in_at = source.metadata.get("check_in_at")
            index = next(
                (
                    i
                    for i, timestamp in enumerate(task.check_ins)
                    if timestamp.isoformat() == check_in_at
                ),
                None,
            )
            if index is None:
                raise DomainError("CHECK_IN_NOT_FOUND", "找不到对应的打卡时间。", 409)
            task.check_ins.pop(index)
            source.metadata["undone"] = True
            if task.type == TaskType.TODO:
                task.status = TaskStatus.ACTIVE
            state.player.total_xp = max(0, state.player.total_xp - source.xp_delta)
            state.player.coins = max(0, state.player.coins - source.coin_delta)
            now = self._now(state)
            reverse = ActivityEvent(
                type=EventType.TASK_UNCOMPLETED,
                entity_id=task.id,
                title=task.title,
                detail="撤销一次完成",
                xp_delta=-source.xp_delta,
                coin_delta=-source.coin_delta,
                occurred_at=now,
                local_date=now.date(),
                metadata={"source_event_id": source.id},
            )
            state.events.insert(0, reverse)
            return reverse, [reverse]

        return self.repository.mutate(operation)

    def list_rewards(self, include_archived: bool = False) -> list[Reward]:
        rewards = self.repository.load().rewards
        return rewards if include_archived else [reward for reward in rewards if not reward.archived]

    def create_reward(self, draft: RewardDraft) -> Reward:
        def operation(state: AppState) -> tuple[Reward, list[ActivityEvent]]:
            now = self._now(state)
            reward = Reward(**draft.model_dump(), created_at=now, updated_at=now)
            state.rewards.append(reward)
            return reward, []

        return self.repository.mutate(operation)

    def update_reward(self, reward_id: str, changes: dict[str, Any]) -> Reward:
        allowed = {"title", "description", "icon", "cost"}
        if invalid := set(changes) - allowed:
            raise DomainError("INVALID_FIELDS", "奖励包含不能修改的字段。", details={"fields": list(invalid)})

        def operation(state: AppState) -> tuple[Reward, list[ActivityEvent]]:
            reward = self._find(state.rewards, reward_id, "奖励")
            current = {
                "title": reward.title,
                "description": reward.description,
                "icon": reward.icon,
                "cost": reward.cost,
            }
            candidate = RewardDraft.model_validate({**current, **changes})
            for field, value in candidate.model_dump().items():
                setattr(reward, field, value)
            reward.updated_at = self._now(state)
            return reward, []

        return self.repository.mutate(operation)

    def archive_reward(self, reward_id: str) -> Reward:
        def operation(state: AppState) -> tuple[Reward, list[ActivityEvent]]:
            reward = self._find(state.rewards, reward_id, "奖励")
            reward.archived = True
            reward.updated_at = self._now(state)
            return reward, []

        return self.repository.mutate(operation)

    def redeem_reward(self, reward_id: str, idempotency_key: str | None = None) -> ActivityEvent:
        def operation(state: AppState) -> tuple[ActivityEvent, list[ActivityEvent]]:
            if idempotency_key and idempotency_key in state.idempotency_keys:
                return self._find(state.events, state.idempotency_keys[idempotency_key], "兑换记录"), []
            reward = self._find(state.rewards, reward_id, "奖励")
            if reward.archived:
                raise DomainError("REWARD_ARCHIVED", "这个奖励已经归档。", 409)
            if state.player.coins < reward.cost:
                missing = reward.cost - state.player.coins
                raise DomainError(
                    "INSUFFICIENT_COINS",
                    f"金币不足，还需要 {missing} 枚金币。",
                    409,
                    {"missing": missing},
                )
            state.player.coins -= reward.cost
            now = self._now(state)
            event = ActivityEvent(
                type=EventType.REWARD_REDEEMED,
                entity_id=reward.id,
                title=reward.title,
                detail="奖励兑换",
                coin_delta=-reward.cost,
                occurred_at=now,
                local_date=now.date(),
            )
            state.events.insert(0, event)
            if idempotency_key:
                state.idempotency_keys[idempotency_key] = event.id
            return event, [event]

        return self.repository.mutate(operation)

    def update_penalty(self, penalty_id: str, update: PenaltyUpdate) -> Penalty:
        changes = update.model_dump(exclude_unset=True)

        def operation(state: AppState) -> tuple[Penalty, list[ActivityEvent]]:
            penalty = self._find(state.penalties, penalty_id, "惩罚内容")
            for field, value in changes.items():
                setattr(penalty, field, value)
            return penalty, []

        return self.repository.mutate(operation)

    @staticmethod
    def _select_penalty(state: AppState, task: QuestTask, source_date: date) -> Penalty | None:
        available = [penalty for penalty in state.penalties if penalty.enabled]
        if not available:
            return None
        if task.penalty_id and task.penalty_id != "random":
            selected = next(
                (penalty for penalty in available if penalty.id == task.penalty_id), None
            )
            if selected:
                return selected
        digest = hashlib.sha256(f"{task.id}-{source_date.isoformat()}".encode()).digest()
        return available[int.from_bytes(digest[:8], "big") % len(available)]

    def evaluate_penalties(self, as_of: date | None = None) -> list[PenaltyRecord]:
        def operation(state: AppState) -> tuple[list[PenaltyRecord], list[ActivityEvent]]:
            today = as_of or self._today(state)
            previous = today - timedelta(days=1)
            now = self._now(state)
            created: list[PenaltyRecord] = []
            events: list[ActivityEvent] = []
            for task in state.tasks:
                if not task.penalty_enabled or task.status == TaskStatus.ARCHIVED:
                    continue
                candidates: list[tuple[date, str]] = []
                if (
                    task.type == TaskType.TODO
                    and task.status != TaskStatus.COMPLETED
                    and task.due_date
                    and task.due_date < today
                ):
                    candidates.append((task.due_date, f"一次任务已于 {task.due_date} 超时"))
                created_date = self._date_of(task.created_at, state)
                if created_date <= previous:
                    count = self._check_in_count(task, previous, state)
                    if (
                        task.type == TaskType.DAILY
                        and previous.isoweekday() in task.weekdays
                        and count == 0
                    ):
                        candidates.append((previous, "周期任务在计划日内未完成"))
                    if task.type == TaskType.HABIT and count < task.target_count:
                        candidates.append(
                            (previous, f"习惯只完成 {count} / {task.target_count} 次")
                        )
                for source_date, reason in candidates:
                    if any(
                        record.task_id == task.id and record.status == PenaltyStatus.PENDING
                        for record in state.penalty_records
                    ):
                        break
                    if any(
                        record.task_id == task.id and record.source_date == source_date
                        for record in state.penalty_records
                    ):
                        continue
                    penalty = self._select_penalty(state, task, source_date)
                    if penalty is None:
                        continue
                    record = PenaltyRecord(
                        task_id=task.id,
                        task_title=task.title,
                        penalty_id=penalty.id,
                        penalty_title=penalty.title,
                        penalty_icon=penalty.icon,
                        reason=reason,
                        source_date=source_date,
                        assigned_at=now,
                    )
                    event = ActivityEvent(
                        type=EventType.PENALTY_ASSIGNED,
                        entity_id=record.id,
                        title=penalty.title,
                        detail=reason,
                        occurred_at=now,
                        local_date=today,
                        metadata={"task_id": task.id, "source_date": source_date.isoformat()},
                    )
                    state.penalty_records.insert(0, record)
                    state.events.insert(0, event)
                    created.append(record)
                    events.append(event)
            return created, events

        return self.repository.mutate(operation)

    def complete_penalty(self, record_id: str) -> PenaltyRecord:
        def operation(state: AppState) -> tuple[PenaltyRecord, list[ActivityEvent]]:
            record = self._find(state.penalty_records, record_id, "惩罚记录")
            if record.status == PenaltyStatus.COMPLETED:
                return record, []
            now = self._now(state)
            record.status = PenaltyStatus.COMPLETED
            record.completed_at = now
            event = ActivityEvent(
                type=EventType.PENALTY_COMPLETED,
                entity_id=record.id,
                title=record.penalty_title,
                detail=f"来源任务：{record.task_title}",
                occurred_at=now,
                local_date=now.date(),
                metadata={"task_id": record.task_id},
            )
            state.events.insert(0, event)
            return record, [event]

        return self.repository.mutate(operation)

    def save_review(self, review_date: date, draft: DailyReviewDraft) -> DailyReview:
        def operation(state: AppState) -> tuple[DailyReview, list[ActivityEvent]]:
            review = DailyReview(
                date=review_date,
                **draft.model_dump(),
                updated_at=self._now(state),
            )
            state.reviews[review_date.isoformat()] = review
            return review, []

        review = self.repository.mutate(operation)
        self.repository.write_review_markdown(review)
        return review

    def build_ai_context(self) -> str:
        state = self.repository.load()
        today = self._today(state)
        recent_start = today - timedelta(days=29)
        recent_events = [event for event in state.events if event.local_date >= recent_start]
        today_tasks = [task for task in state.tasks if self._scheduled(task, today)]
        overdue = [
            task
            for task in state.tasks
            if task.type == TaskType.TODO
            and task.status == TaskStatus.ACTIVE
            and task.due_date
            and task.due_date < today
        ]
        habits = [
            task
            for task in state.tasks
            if task.type == TaskType.HABIT and task.status == TaskStatus.ACTIVE
        ]

        def bullet(items: list[str]) -> str:
            return "\n".join(f"- {item}" for item in items) or "- 无"

        reviews = sorted(state.reviews.values(), key=lambda item: item.date, reverse=True)[:7]
        review_lines = [
            f"{review.date}: {review.wins or review.notes or '（已记录）'}" for review in reviews
        ]
        redemptions = [
            event for event in recent_events if event.type == EventType.REWARD_REDEEMED
        ][-10:]
        content = (
            "# QuestDay Context\n\n"
            f"- Generated at: {self._now(state).isoformat()}\n"
            f"- Timezone: {state.settings.timezone}\n"
            f"- Data range: {recent_start.isoformat()} to {today.isoformat()}\n\n"
            "## Player\n\n"
            f"- Nickname: {state.player.nickname}\n"
            f"- Total XP: {state.player.total_xp}\n"
            f"- Coins: {state.player.coins}\n"
            f"- Current streak: {state.player.current_streak}\n\n"
            "## Today's Plan\n\n"
            f"{bullet([task.title for task in today_tasks])}\n\n"
            "## Overdue Tasks\n\n"
            f"{bullet([f'{task.title}（截止 {task.due_date}）' for task in overdue])}\n\n"
            "## Active Habits\n\n"
            f"{bullet([f'{task.title}（每日 {task.target_count} 次）' for task in habits])}\n\n"
            "## 30-Day Summary\n\n"
            f"- Completed/check-in events: {sum(event.type in {EventType.TASK_COMPLETED, EventType.HABIT_CHECKED} for event in recent_events)}\n"
            f"- XP earned: {sum(max(0, event.xp_delta) for event in recent_events)}\n"
            f"- Coins earned: {sum(max(0, event.coin_delta) for event in recent_events)}\n"
            f"- Penalties assigned: {sum(event.type == EventType.PENALTY_ASSIGNED for event in recent_events)}\n\n"
            "## Recent Daily Reviews\n\n"
            f"{bullet(review_lines)}\n\n"
            "## Recent Reward Redemptions\n\n"
            f"{bullet([f'{event.local_date}: {event.title}' for event in redemptions])}\n"
        )
        self.repository.write_ai_context(content)
        return content

    def stats(self, days: int) -> dict[str, Any]:
        state = self.repository.load()
        end = self._today(state)
        start = end - timedelta(days=days - 1)
        events = [event for event in state.events if start <= event.local_date <= end]
        return {
            "range": f"{days}d",
            "from": start.isoformat(),
            "to": end.isoformat(),
            "completed": sum(
                event.type in {EventType.TASK_COMPLETED, EventType.HABIT_CHECKED}
                for event in events
            ),
            "xpEarned": sum(max(0, event.xp_delta) for event in events),
            "coinsEarned": sum(max(0, event.coin_delta) for event in events),
            "coinsSpent": -sum(min(0, event.coin_delta) for event in events),
            "penaltiesAssigned": sum(
                event.type == EventType.PENALTY_ASSIGNED for event in events
            ),
        }
