import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone

from config import DATA_DIR
from models.comic import ComicWrite
from services import image
from services.storage import mutate_json, path_lock, read_json_file

COMIC_FILE = DATA_DIR / "comics.json"


class ComicConflict(Exception):
    pass


def _read() -> dict:
    with path_lock(COMIC_FILE):
        return read_json_file(COMIC_FILE, {})


def _reading_state(records):
    favorites, positions = [], {}
    for key, record in records.items():
        if record.get("favorite"):
            favorites.append(key)
        point = record.get("resume")
        if point:
            number = next((i for i, page in enumerate(record["pages"], 1) if page["id"] == point["pageId"]), None)
            if number:
                positions[key] = {**point, "number": number}
    state = {"favorites": favorites, "positions": positions}
    state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    return state


def reading_state(change=None):
    if change is None:
        return _reading_state(_read())

    def write(records):
        # Reading and editing share the file lock, but reading never increments the editor revision.
        for key, favorite in change.favorites.items():
            if key not in records:
                raise KeyError(key)
            records[key]["favorite"] = favorite
        for key, point in change.positions.items():
            record = records.get(key)
            if not record or not any(page["id"] == point.pageId for page in record["pages"]):
                if change.legacy:
                    continue
                raise KeyError(key)
            if not change.legacy or not record.get("resume"):
                record["resume"] = {**point.model_dump(), "readAt": datetime.now(timezone.utc).isoformat()}
        return _reading_state(records)

    return mutate_json(COMIC_FILE, {}, write)


def _image_ids(pages: list[dict]) -> set[str]:
    return {page[key] for page in pages for key in ("originalId", "cleanId") if page.get(key)}


def _detail(record: dict, assets: dict | None = None) -> dict:
    return {
        **record,
        "images": image.describe_images(_image_ids(record["pages"])) if assets is None else assets,
    }


def list_comics() -> list[dict]:
    records = sorted(_read().values(), key=lambda record: record["updatedAt"], reverse=True)
    cover_ids = {record["pages"][0]["originalId"] for record in records}
    clean_ids = {page["cleanId"] for record in records for page in record["pages"] if page.get("cleanId")}
    assets = image.describe_images(cover_ids | clean_ids)
    return [
        {
            "id": record["id"],
            "title": record["title"],
            "pageCount": len(record["pages"]),
            "cleanCount": sum(page.get("cleanId") in assets for page in record["pages"]),
            "cover": assets.get(record["pages"][0]["originalId"]),
        }
        for record in records
    ]


def get_comic(comic_id: str) -> dict:
    return _detail(_read()[comic_id])


def save_comic(body: ComicWrite, comic_id: str | None = None) -> dict:
    title = body.title.strip()
    if not title:
        raise ValueError("请输入漫画标题")
    pages = [page.model_dump(mode="json") for page in body.pages]
    if len({page["id"] for page in pages}) != len(pages):
        raise ValueError("漫画页 ID 重复")
    for page in pages:
        if page["cleanId"] == page["originalId"]:
            raise ValueError("原图和无字图须使用不同的图片")
        blocks = page["blocks"]
        if len({block["id"] for block in blocks}) != len(blocks):
            raise ValueError("同一页的台词 ID 重复")
        for block in blocks:
            if any(
                len(polygon) < 3 or any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in polygon)
                for polygon in block["polygons"]
            ):
                raise ValueError("文字区域坐标无效")

    ids = _image_ids(pages)
    assets = image.describe_images(ids)

    def write(records):
        previous = records[comic_id] if comic_id is not None else None
        if previous and body.revision != previous["revision"]:
            raise ComicConflict("漫画已在其他窗口更新，请保留当前修改后重新打开")
        old_pages = {page["id"]: page for page in previous["pages"]} if previous else {}
        for page in pages:
            for key in ("originalId", "cleanId"):
                value = page[key]
                if value and value not in assets and value != old_pages.get(page["id"], {}).get(key):
                    raise ValueError("所选图片已从图库删除，请重新选择")
        record = {
            "id": comic_id or image.new_id(),
            "title": title,
            "revision": previous["revision"] + 1 if previous else 1,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "pages": pages,
        }
        if previous:
            record["favorite"] = previous.get("favorite", False)
            point = previous.get("resume")
            if point and any(page["id"] == point["pageId"] for page in pages):
                record["resume"] = point
        records[record["id"]] = record
        return deepcopy(record)

    return _detail(mutate_json(COMIC_FILE, {}, write), assets)


def delete_comic(comic_id: str, revision: int) -> None:
    def remove(records):
        if records[comic_id]["revision"] != revision:
            raise ComicConflict("漫画已更新，请刷新后再删除")
        del records[comic_id]

    mutate_json(COMIC_FILE, {}, remove)
