from pydantic import BaseModel


class AchievementItemResponse(BaseModel):
    key: str
    name: str
    description: str
    category: str
    icon: str
    points: int
    target: int
    current_value: int
    progress: float
    unlocked: bool
    unlocked_at: str | None = None
    seen_at: str | None = None


class AchievementActionResponse(BaseModel):
    recorded: bool
    newly_unlocked: list[AchievementItemResponse] = []


class NoteExportRequest(BaseModel):
    export_id: str
