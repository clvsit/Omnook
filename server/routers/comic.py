import logging

from fastapi import APIRouter, HTTPException, Query

from models.comic import ComicOCR, ComicWrite, ComicReadingChange
from services import comic, comic_ocr

router = APIRouter(prefix="/api/comics", tags=["漫画"])
logger = logging.getLogger(__name__)


@router.get("")
def list_comics():
    return {"comics": comic.list_comics()}


@router.post("", status_code=201)
def create_comic(body: ComicWrite):
    try:
        return comic.save_comic(body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/ocr")
def run_ocr(body: ComicOCR):
    try:
        return {"blocks": comic_ocr.recognize(body.imageId, body.language, body.order)}
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, "图库中找不到图片") from exc
    except comic_ocr.OCRBusy as exc:
        raise HTTPException(409, str(exc)) from exc
    except comic_ocr.OCRUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logger.exception("Comic OCR failed")
        raise HTTPException(503, "OCR 执行失败，请检查后端日志和本地模型是否已就绪") from exc


@router.get("/reading")
def get_reading(revision: str = ""):
    state = comic.reading_state()
    return {"revision": revision} if state["revision"] == revision else state


@router.put("/reading")
def update_reading(body: ComicReadingChange):
    try:
        return comic.reading_state(body)
    except KeyError as exc:
        raise HTTPException(404, "漫画或页面已删除，请刷新漫画库") from exc


@router.get("/{comic_id}")
def get_comic(comic_id: str):
    try:
        return comic.get_comic(comic_id)
    except KeyError as exc:
        raise HTTPException(404, "漫画不存在") from exc


@router.put("/{comic_id}")
def update_comic(comic_id: str, body: ComicWrite):
    try:
        return comic.save_comic(body, comic_id)
    except KeyError as exc:
        raise HTTPException(404, "漫画不存在") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except comic.ComicConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.delete("/{comic_id}", status_code=204)
def delete_comic(comic_id: str, revision: int = Query(ge=1)):
    try:
        comic.delete_comic(comic_id, revision)
    except KeyError as exc:
        raise HTTPException(404, "漫画不存在") from exc
    except comic.ComicConflict as exc:
        raise HTTPException(409, str(exc)) from exc
