from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from models.rss_papers import ClassifyRequest
from routers.rss_ai import protect_write
from services import rss_papers
from services.rss_ai_store import StoreError

router = APIRouter(prefix="/api/rss/papers", tags=["RSS papers"])


@router.get("/status")
def status(feedId: str):
    try:
        return rss_papers.overview(feedId)
    except KeyError:
        raise HTTPException(404, "订阅源不存在。")
    except StoreError as exc:
        raise HTTPException(exc.status, exc.message)


@router.post("/jobs", status_code=202)
async def classify(body: ClassifyRequest, request: Request):
    protect_write(request)
    try:
        return await rss_papers.submit(body)
    except KeyError:
        raise HTTPException(404, "订阅源不存在。")
    except StoreError as exc:
        return JSONResponse({"detail": exc.message, "errorCode": exc.code}, status_code=exc.status)


@router.post("/jobs/{job_id}/cancel")
async def cancel(job_id: str, request: Request):
    protect_write(request)
    try:
        return {"success": True, "job": await rss_papers.cancel(job_id)}
    except KeyError:
        raise HTTPException(404, "分类任务不存在。")
