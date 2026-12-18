"""书签缩略图相关路由。"""

from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from models.bookmark import BookmarkActivity, BookmarkStateUpdate
from services import bookmark as bookmark_svc
from services.storage import IMAGE_MAX_FILE_SIZE, read_upload_limited

router = APIRouter(prefix="/api/bookmarks", tags=["书签"])


@router.get("")
def get_bookmarks(revision: str | None = None):
    return bookmark_svc.read_bookmark_state(revision)


@router.put("")
def save_bookmarks(body: BookmarkStateUpdate):
    try:
        state = bookmark_svc.write_bookmark_state(body.model_dump(exclude_unset=True))
    except bookmark_svc.BookmarkConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"success": True, "updatedAt": state["updatedAt"]}


@router.patch("/activity")
def update_activity(body: BookmarkActivity):
    try:
        return bookmark_svc.update_activity(body.action, body.id)
    except KeyError as exc:
        raise HTTPException(404, "链接或目录已不存在") from exc


@router.post("/{bookmark_id}/image")
async def upload_bookmark_image(bookmark_id: str, file: UploadFile = File(...)):
    """为书签上传缩略图（覆盖已有图片）。"""
    suffix = Path(file.filename or "").suffix.lower()
    try:
        content = await read_upload_limited(file, IMAGE_MAX_FILE_SIZE)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        await file.close()
    try:
        name = await run_in_threadpool(bookmark_svc.upload_bookmark_image, bookmark_id, suffix, content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    source = bookmark_svc.bookmark_image_path(bookmark_id)
    return {"success": True, "imageName": name, "imageVersion": str(source.stat().st_mtime_ns)}


@router.get("/{bookmark_id}/image")
def get_bookmark_image(bookmark_id: str):
    """获取书签缩略图。"""
    img = bookmark_svc.bookmark_image_path(bookmark_id)
    if not img or not img.exists():
        raise HTTPException(status_code=404, detail="缩略图不存在")
    return FileResponse(str(img))


@router.get("/{bookmark_id}/thumbnail")
def get_bookmark_thumbnail(bookmark_id: str, v: str = ""):
    img = bookmark_svc.bookmark_thumbnail_path(bookmark_id)
    if not img:
        raise HTTPException(status_code=404, detail="缩略图不存在")
    source = bookmark_svc.bookmark_image_path(bookmark_id)
    current_version = str(source.stat().st_mtime_ns) if source else ""
    cache = "private, max-age=31536000, immutable" if v and v == current_version else "private, no-cache"
    return FileResponse(str(img), headers={"Cache-Control": cache})


@router.delete("/{bookmark_id}/image")
def delete_bookmark_image(bookmark_id: str):
    """删除书签缩略图。"""
    bookmark_svc.delete_bookmark_image(bookmark_id)
    return {"success": True}
