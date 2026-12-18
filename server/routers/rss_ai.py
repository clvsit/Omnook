"""RSS AI endpoints. Paid operations require explicit consent and trusted origin."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from models.rss_ai import SummaryRequest
from services import rss_ai
from services.rss_ai_store import StoreError

router = APIRouter(prefix="/api/rss/ai", tags=["RSS AI"])
LOCAL_ORIGINS = {"http://127.0.0.1:5174", "http://localhost:5174", "http://127.0.0.1:8765", "http://localhost:8765",
                 "tauri://localhost", "http://tauri.localhost"}


def protect_write(request: Request):
    if request.headers.get("X-RSS-AI-Request") != "1":
        raise HTTPException(403, "AI 操作需要专用请求标识。")
    origin = request.headers.get("origin")
    try:
        allowed = rss_ai.settings()["allowed_origins"]
        if not isinstance(allowed, list) or not all(isinstance(value, str) for value in allowed) or "*" in allowed:
            raise ValueError
    except (ValueError, TypeError):
        raise HTTPException(503, "RSS AI 请求来源配置无效。")
    if origin and origin not in LOCAL_ORIGINS and origin not in allowed:
        raise HTTPException(403, "当前页面来源未获准调用 AI。")
    if request.headers.get("sec-fetch-site") == "cross-site" and not origin:
        raise HTTPException(403, "跨站 AI 请求已拒绝。")


@router.get("/status")
def status():
    return {"success": True, **rss_ai.status()}


@router.get("/items/{item_id}/summary")
def summary(item_id: str):
    try:
        return rss_ai.get_summary(item_id)
    except KeyError:
        raise HTTPException(404, "文章不存在。")


@router.post("/items/{item_id}/summary")
async def generate(item_id: str, body: SummaryRequest, request: Request):
    protect_write(request)
    try:
        status_code, payload = await rss_ai.submit(item_id, body)
        return JSONResponse(payload, status_code=status_code)
    except KeyError:
        raise HTTPException(404, "文章不存在。")
    except StoreError as exc:
        return JSONResponse({"detail": exc.message, "errorCode": exc.code}, status_code=exc.status)


@router.get("/jobs/{job_id}")
def job(job_id: str):
    try:
        return {"success": True, "job": rss_ai.public_job(rss_ai.store.read_job(job_id))}
    except KeyError:
        raise HTTPException(404, "总结任务不存在。")


@router.post("/jobs/{job_id}/cancel")
async def cancel(job_id: str, request: Request):
    protect_write(request)
    try:
        return {"success": True, "job": await rss_ai.cancel(job_id)}
    except KeyError:
        raise HTTPException(404, "总结任务不存在。")
