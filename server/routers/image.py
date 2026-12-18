"""图片管理接口：目录与图片增删改查。"""

import mimetypes
from pathlib import Path
from typing import Literal

from fastapi import Request, APIRouter, File, Form, HTTPException, UploadFile, Query
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from config import IMAGE_EXTENSIONS
from models.image import FolderCreate, FolderUpdate, ImageActivity, ImageBatchDelete, ImageBatchMove, ImageUpdate
from services import image as image_svc
from services.storage import GALLERY_MAX_FILES, IMAGE_MAX_FILE_SIZE, read_upload_limited

router = APIRouter(prefix="/api/image", tags=["图片管理"])


@router.get("/activity")
def get_activity(revision: str = ""):
    state = image_svc.image_activity()
    return {"revision": revision} if state["revision"] == revision else state


@router.put("/activity")
def update_activity(body: ImageActivity):
    try:
        return image_svc.image_activity(body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="图片不存在") from exc


@router.get("/folders")
def list_folders():
    return {"success": True, "folders": image_svc.list_folders()}


@router.post("/folders")
def create_folder(body: FolderCreate):
    try:
        folder = image_svc.create_folder(body.name, body.parentId)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    except KeyError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    return {"success": True, "folder": folder}


@router.put("/folders/{folder_id}")
def update_folder(folder_id: str, body: FolderUpdate):
    try:
        folder = image_svc.update_folder(
            folder_id,
            name=body.name,
            parent_id=body.parentId,
            move_parent="parentId" in body.model_fields_set,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True, "folder": folder}


@router.delete("/folders/{folder_id}")
def delete_folder(folder_id: str):
    try:
        image_svc.delete_folder(folder_id)
    except (KeyError, ValueError) as exc:
        status = 404 if isinstance(exc, KeyError) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    return {"success": True}


@router.get("")
def list_images(folderId: str | None = None, offset: int | None = Query(None, ge=0),
                limit: int = Query(120, ge=1, le=500), keyword: str = "", sort: str = "recent",
                collection: Literal["", "favorites", "history"] = ""):
    if offset is not None or collection:
        return {"success": True, **image_svc.list_image_page(folderId, keyword, sort, offset or 0, limit, collection)}
    try:
        images = image_svc.list_images(folderId)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "images": images}


@router.post("/upload")
async def upload_images(folderId: str = Form(...), files: list[UploadFile] = File(...)):
    if len(files) > GALLERY_MAX_FILES:
        raise HTTPException(status_code=400, detail=f"单次最多上传 {GALLERY_MAX_FILES} 张图片")
    file_data = []
    try:
        for upload in files:
            suffix = Path(upload.filename or "").suffix.lower()
            if suffix not in IMAGE_EXTENSIONS:
                raise HTTPException(status_code=400, detail=f"{upload.filename or '未命名'}: 不支持的图片格式")
            content = await read_upload_limited(upload, IMAGE_MAX_FILE_SIZE)
            file_data.append((upload.filename or f"image{suffix}", suffix, content))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        for upload in files:
            await upload.close()
    try:
        uploaded = await run_in_threadpool(image_svc.upload_images, folderId, file_data)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "uploaded": uploaded, "count": len(uploaded)}


@router.put("/batch-move")
def batch_move(body: ImageBatchMove):
    try:
        moved = image_svc.move_images(body.ids, body.folderId)
    except (KeyError, ValueError) as exc:
        status = 404 if isinstance(exc, KeyError) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    return {"success": True, "images": moved}


@router.post("/batch-delete")
def batch_delete(body: ImageBatchDelete):
    count = image_svc.delete_images(body.ids)
    return {"success": True, "count": count}


@router.get("/{image_id}/thumbnail")
@router.get("/{image_id}/preview")
@router.get("/{image_id}/file")
def get_image_file(image_id: str, request: Request, v: str = ""):
    try:
        path, version = image_svc.image_derivative_path(image_id, request.url.path.rsplit("/", 1)[-1])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        str(path),
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable" if v and v == version else "private, no-cache", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/{image_id}")
def update_image(image_id: str, body: ImageUpdate):
    try:
        image = image_svc.update_image(
            image_id,
            title=body.title,
            description=body.description,
            folder_id=body.folderId,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "image": image}


@router.delete("/{image_id}")
def delete_image(image_id: str):
    try:
        image_svc.delete_image(image_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True}
