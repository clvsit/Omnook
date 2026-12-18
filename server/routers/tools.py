"""Shared choice wheel settings, favorites and completed spins."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from config import DATA_DIR
from services.storage import path_lock, read_json_file, write_json_file

router = APIRouter(prefix="/api/tools", tags=["工具台"])
TOOLS_FILE = DATA_DIR / "tools.json"


class Option(BaseModel):
    label: str = Field(max_length=40)
    weight: float = Field(ge=0, le=1000, allow_inf_nan=False)


class Group(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=40)
    options: list[Option] = Field(min_length=2, max_length=24)

    @model_validator(mode="after")
    def playable(self):
        if not self.name.strip() or any(not item.label.strip() for item in self.options):
            raise ValueError("组合名称和选项不能为空")
        if sum(item.weight > 0 for item in self.options) < 2:
            raise ValueError("至少需要两个有效选项")
        return self


class Draft(BaseModel):
    presetId: str = Field(default="custom", max_length=80)
    selectedGroupId: str = Field(default="", max_length=100)
    options: list[Option] = Field(max_length=24)


class Spin(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=40)
    source: str = Field(max_length=80)


class Change(BaseModel):
    favorite: bool | None = None
    stars: dict[str, bool] = Field(default_factory=dict)
    groups: list[Group] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    draft: Draft | None = None
    legacy: bool = False
    spin: Spin | None = None
    clear: bool = False


def _load():
    data = read_json_file(TOOLS_FILE, None) if TOOLS_FILE.exists() else {}
    if not isinstance(data, dict):
        raise HTTPException(500, "工具台数据无法读取，已停止写入")
    return data


def _wheel(data):
    return {"revision": "empty", "groups": [], "draft": None, "favorite": False,
            "stars": [], "history": [], "uses": 0, **data.get("choiceWheel", {})}


def _public(wheel):
    return {key: value for key, value in wheel.items() if key != "events"}


@router.get("/choice-wheel")
def get_wheel(revision: str = ""):
    with path_lock(TOOLS_FILE):
        wheel = _wheel(_load())
        return {"revision": revision} if revision == wheel["revision"] else _public(wheel)


@router.patch("/choice-wheel")
def update_wheel(body: Change):
    with path_lock(TOOLS_FILE):
        data = _load()
        wheel = _wheel(data)
        groups = {g["id"]: g for g in wheel["groups"] if g["id"] not in body.removed}
        aliases = {}
        for group in body.groups:
            entry = group.model_dump()
            if body.legacy and group.id in groups:
                continue
            duplicate = next((g for g in groups.values() if g["name"] == group.name and g["id"] != group.id), None)
            if duplicate:
                if not body.legacy:
                    raise HTTPException(409, "其他设备已保存同名组合，请换一个名称")
                if duplicate["options"] == entry["options"]:
                    aliases[group.id] = duplicate["id"]
                    continue
                number = 2
                while True:
                    suffix = f" ({number})"
                    entry["name"] = group.name[:40-len(suffix)] + suffix
                    if not any(g["name"] == entry["name"] for g in groups.values()):
                        break
                    number += 1
            groups[group.id] = entry
        wheel["groups"] = list(groups.values())
        if body.draft and (not body.legacy or not wheel["draft"]):
            wheel["draft"] = body.draft.model_dump()
        if wheel["draft"]:
            key = wheel["draft"]["selectedGroupId"]
            wheel["draft"]["selectedGroupId"] = key if key in groups else aliases.get(key, "")
        if body.favorite is not None:
            wheel["favorite"] = body.favorite
        stars = set(wheel["stars"])
        for key, active in body.stars.items():
            if active:
                stars.add(key)
            else:
                stars.discard(key)
        wheel["stars"] = sorted(stars.intersection(groups))
        if body.clear:
            wheel.update(history=[], uses=0)
        events = wheel.get("events", [])
        if body.spin and body.spin.id not in events:
            event = {**body.spin.model_dump(), "time": datetime.now(timezone.utc).isoformat()}
            wheel["events"] = [body.spin.id, *events[:127]]
            wheel["history"] = [event, *wheel["history"][:7]]
            wheel["uses"] += 1
        wheel["revision"] = uuid4().hex
        data["choiceWheel"] = wheel
        write_json_file(TOOLS_FILE, data)
        return _public(wheel)
