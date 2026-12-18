"""RSS information inbox API."""

from datetime import date
from typing import Annotated
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from models.rss import (
    RssBatchUpdate,
    RssCategoryCreate,
    RssCategoryDelete,
    RssCategoryMerge,
    RssCategoryRename,
    RssDiscoverRequest,
    RssFeedCreate,
    RssFeedUpdate,
    RssItemUpdate,
    RssOpmlImport,
)
from services import rss as rss_svc
from services import rss_article
from models.rss_papers import Topic

router = APIRouter(prefix="/api/rss", tags=["RSS"])


@router.get("/feeds")
def list_feeds():
    return {"success": True, "feeds": rss_svc.list_feeds()}


@router.post("/feeds")
def add_feed(body: RssFeedCreate):
    try:
        feed = rss_svc.add_feed(body.model_dump())
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    result = rss_svc.refresh_feed(feed["id"])
    saved = next((row for row in rss_svc.list_feeds() if row["id"] == feed["id"]), feed)
    return {"success": True, "feed": saved, "refresh": result}


@router.patch("/feeds/{feed_id}")
def update_feed(feed_id: str, body: RssFeedUpdate):
    try:
        feed = rss_svc.update_feed(feed_id, body.model_dump(exclude_unset=True))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "feed": feed}


@router.delete("/feeds/{feed_id}")
def delete_feed(feed_id: str, keepFavorites: bool = True):
    try:
        result = rss_svc.delete_feed(feed_id, keepFavorites)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True, **result}


@router.post("/discover")
def discover(body: RssDiscoverRequest):
    try:
        return {"success": True, **rss_svc.discover(body.url)}
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/feeds/{feed_id}/refresh")
def refresh_feed(feed_id: str, force: bool = False):
    try:
        result = rss_svc.refresh_feed(feed_id, force=force)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return result


@router.post("/refresh")
def refresh_all(failedOnly: bool = False):
    return rss_svc.refresh_all(failed_only=failedOnly)


@router.post("/feeds/{feed_id}/read-older")
def mark_older_unread_read(feed_id: str, months: int = Query(default=3, ge=1, le=6)):
    try:
        return {"success": True, **rss_svc.mark_older_unread_read(feed_id, months)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/feeds/{feed_id}/read-older-than-three-months", include_in_schema=False)
def mark_three_months_unread_read(feed_id: str):
    # Preserve existing callers while the reading UI uses the configurable endpoint.
    return mark_older_unread_read(feed_id, months=3)


@router.get("/reading")
def reading_changes(revision: str = "", itemId: str | None = None):
    return rss_svc.reading_changes(revision, itemId)


@router.delete("/reading/history")
def clear_reading_history():
    return {"success": True, "cleared": rss_svc.clear_reading_history()}


@router.get("/items")
def list_items(
    feedId: str | None = None,
    category: str | None = None,
    status: str = Query(default="all", pattern="^(all|unread|favorite|history|later|archived)$"),
    keyword: str | None = None,
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=100, ge=1, le=500),
    includeContent: bool = True,
    date_filter: Annotated[date | None, Query(alias="date", description="按北京时间筛选单日条目")] = None,
    paperTopic: Topic | Literal["unclassified"] | None = None,
):
    result = rss_svc.list_items(feedId, category, status, keyword, page, pageSize, includeContent, date_filter=date_filter, paper_topic=paperTopic)
    return {"success": True, **result}


@router.get("/items/{item_id}")
def get_item(item_id: str):
    try:
        return {"success": True, "item": rss_svc.get_item(item_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/items/{item_id}/save-article")
def save_item_article(item_id: str):
    try:
        return {"success": True, **rss_article.save_item(item_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (rss_svc.RssError, OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/refresh/jobs", status_code=202)
def start_refresh_job(failedOnly: bool = False):
    return rss_svc.start_refresh_job(failedOnly)


@router.get("/refresh/jobs/current")
def refresh_job():
    return rss_svc.refresh_job()


@router.get("/refresh/jobs/{job_id}")
def get_refresh_job(job_id: str):
    try:
        return rss_svc.refresh_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/items/{item_id}")
def update_item(item_id: str, body: RssItemUpdate):
    try:
        item = rss_svc.update_item(item_id, body.model_dump(exclude_unset=True))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True, "item": item}


@router.post("/items/batch")
def update_items(body: RssBatchUpdate):
    changes = body.model_dump(exclude={"ids"}, exclude_unset=True)
    return {"success": True, "updated": rss_svc.update_items(body.ids, changes)}


@router.get("/status")
def get_status():
    return {"success": True, **rss_svc.status()}


@router.get("/opml")
def export_opml():
    xml = rss_svc.export_opml()
    return Response(
        content=xml,
        media_type="text/xml; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myhome-rss.opml"'},
    )


@router.post("/opml")
def import_opml(body: RssOpmlImport):
    try:
        result = rss_svc.import_opml(body.xml)
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, **result}


@router.get("/categories")
def list_categories():
    return {"success": True, "categories": rss_svc.list_categories()}


@router.post("/categories")
def add_category(body: RssCategoryCreate):
    try:
        category = rss_svc.add_category(body.name)
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "category": category}


@router.post("/categories/rename")
def rename_category(body: RssCategoryRename):
    try:
        category = rss_svc.rename_category(body.oldName, body.newName)
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "category": category}


@router.post("/categories/merge")
def merge_categories(body: RssCategoryMerge):
    try:
        result = rss_svc.merge_categories(body.source, body.target)
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, **result}


@router.post("/categories/delete")
def delete_category(body: RssCategoryDelete):
    try:
        result = rss_svc.delete_category(body.name, body.reassignTo)
    except rss_svc.RssError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, **result}
