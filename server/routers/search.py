"""Global search API."""

from fastapi import APIRouter, Query

from services.search import DEFAULT_TYPES, search as run_search

router = APIRouter(prefix="/api/search", tags=["搜索"])


@router.get("")
def search(
    q: str = Query(default="", max_length=120),
    types: str | None = Query(default=None, description="Comma-separated type filters"),
    perType: int = Query(default=8, ge=1, le=20),
):
    selected = [item.strip() for item in (types or "").split(",") if item.strip()] if types else list(DEFAULT_TYPES)
    return {"success": True, **run_search(q, selected, perType)}
