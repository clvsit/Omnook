"""Prompt 与图片相关路由。"""

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from models.prompt import CategoryCreate, CategoryUpdate, GalleryImageMove, GalleryImagesMove, GalleryVariantUpdate, PromptBatchMove, PromptCreate, PromptReorder, PromptUpdate, VariantCreate, VariantReorder
from services import prompt as prompt_svc
from services import prompt_cleanup
from models.prompt import PromptActivity, PromptOrphanCleanup
from services.storage import GALLERY_MAX_FILES, IMAGE_MAX_FILE_SIZE, read_upload_limited

router = APIRouter(prefix="/api/prompts", tags=["Prompt"])

_IMAGE_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".svg": "image/svg+xml",
}


def _image_media_type(path: Path) -> str:
    return _IMAGE_MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")


def _timeline_payload(items):
    return [item.model_dump() if hasattr(item, "model_dump") else item.dict() for item in items]


def _model_payload(item):
    return item.model_dump() if hasattr(item, "model_dump") else item.dict()


# ========== 类目 ==========


@router.post("/orphan-assets/scan")
def scan_orphan_assets():
    try:
        return {"success": True, **prompt_cleanup.scan_orphan_assets()}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except OSError:
        raise HTTPException(status_code=500, detail="扫描失败，请检查文件读取权限后重试")


@router.post("/orphan-assets/cleanup")
def cleanup_orphan_assets(body: PromptOrphanCleanup):
    try:
        return {"success": True, **prompt_cleanup.delete_orphan_assets(body.scanId)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except OSError:
        raise HTTPException(status_code=500, detail="清理失败，请重新扫描后重试")


@router.get("/categories")
def list_categories():
    """获取所有 prompt 类目。"""
    return {"success": True, "categories": prompt_svc.list_categories()}


@router.post("/categories")
def create_category(body: CategoryCreate):
    """新建类目。"""
    try:
        cat = prompt_svc.create_category(body.name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "category": cat}


@router.put("/categories/{category_id}")
def update_category(category_id: str, body: CategoryUpdate):
    """更新类目名称。"""
    try:
        cat = prompt_svc.update_category(category_id, body.name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "category": cat}


@router.delete("/categories/{category_id}")
def delete_category(category_id: str):
    """删除类目，同时删除该类目下的所有 prompt。"""
    try:
        prompt_svc.delete_category(category_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True}


# ========== Prompt ==========


@router.get("/activity")
def get_activity(revision: str = ""):
    return prompt_svc.activity_state(revision)


@router.post("/activity")
def update_activity(body: PromptActivity):
    try:
        return prompt_svc.activity_state(change=body)
    except KeyError as exc:
        raise HTTPException(404, "Prompt 不存在") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("")
def list_prompts(categoryId: str = None):
    """获取 prompt 列表，可通过 categoryId 过滤。"""
    return {"success": True, "prompts": prompt_svc.list_prompts(categoryId)}


@router.post("")
def create_prompt(body: PromptCreate):
    """新建 prompt。"""
    try:
        p = prompt_svc.create_prompt(
            body.categoryId,
            body.storylineId,
            body.title,
            body.description,
            body.content,
            prompt_type=body.type,
            timeline=_timeline_payload(body.timeline),
            graph=_model_payload(body.graph),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "prompt": p}


@router.put("/reorder")
def reorder_prompts(body: PromptReorder):
    """调整类目内 prompt 的排序顺序。"""
    try:
        prompt_svc.reorder_prompts(body.categoryId, body.orderedIds, body.storylineId)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True}


@router.post("/move-batch")
def move_prompts(body: PromptBatchMove):
    """一次性迁移选中的 Prompt，故事线连同子项整体迁移。"""
    try:
        result = prompt_svc.move_prompts(body.promptIds, body.categoryId)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, **result}


@router.put("/{prompt_id}")
def update_prompt(prompt_id: str, body: PromptUpdate):
    """更新 prompt。"""
    try:
        fields = dict(
            categoryId=body.categoryId,
            title=body.title,
            description=body.description,
            content=body.content,
            variantId=body.variantId,
            variantName=body.variantName,
            type=body.type,
            timeline=_timeline_payload(body.timeline) if body.timeline is not None else None,
            graph=_model_payload(body.graph) if body.graph is not None else None,
        )
        if "storylineId" in (body.model_fields_set if hasattr(body, "model_fields_set") else body.__fields_set__):
            fields["storylineId"] = body.storylineId
        p = prompt_svc.update_prompt(prompt_id, **fields)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "prompt": p}


@router.delete("/{prompt_id}")
def delete_prompt(prompt_id: str):
    """删除 prompt。"""
    try:
        prompt_svc.delete_prompt(prompt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True}


@router.post("/{prompt_id}/variants")
def create_variant(prompt_id: str, body: VariantCreate):
    try:
        prompt, variant = prompt_svc.create_variant(prompt_id, body.sourceVariantId, body.name)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "prompt": prompt, "variant": variant}


@router.put("/{prompt_id}/variants/reorder")
def reorder_variants(prompt_id: str, body: VariantReorder):
    try:
        prompt = prompt_svc.reorder_variants(prompt_id, body.orderedIds)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "prompt": prompt}


@router.post("/{prompt_id}/variants/{variant_id}/activate")
def activate_variant(prompt_id: str, variant_id: str):
    try:
        prompt = prompt_svc.activate_variant(prompt_id, variant_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "prompt": prompt}


@router.delete("/{prompt_id}/variants/{variant_id}")
def delete_variant(prompt_id: str, variant_id: str):
    try:
        prompt = prompt_svc.delete_variant(prompt_id, variant_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "prompt": prompt}


# ========== Prompt 封面图片 ==========


@router.post("/{prompt_id}/image")
async def upload_prompt_image(prompt_id: str, file: UploadFile = File(...)):
    """为 prompt 上传一张图片（覆盖已有图片）。"""
    suffix = Path(file.filename or "").suffix.lower()
    try:
        content = await read_upload_limited(file, IMAGE_MAX_FILE_SIZE)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        await file.close()
    try:
        result = prompt_svc.upload_prompt_image(prompt_id, suffix, content)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, **result}


@router.get("/{prompt_id}/thumbnail")
def get_prompt_thumbnail(prompt_id: str):
    """获取 prompt 封面缩略图。"""
    img = prompt_svc.prompt_thumbnail_path(prompt_id)
    if not img or not img.exists():
        raise HTTPException(status_code=404, detail="缩略图不存在")
    return FileResponse(
        str(img),
        media_type=_image_media_type(img),
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{prompt_id}/preview")
def get_prompt_preview(prompt_id: str):
    """获取 prompt 的 WebP 压缩预览图。"""
    img = prompt_svc.prompt_preview_path(prompt_id)
    if not img or not img.exists():
        raise HTTPException(status_code=404, detail="预览图不存在")
    return FileResponse(
        str(img),
        media_type=_image_media_type(img),
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{prompt_id}/image")
def get_prompt_image(prompt_id: str):
    """获取 prompt 的图片。"""
    img = prompt_svc.prompt_image_path(prompt_id)
    if not img or not img.exists():
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(
        str(img),
        media_type=_image_media_type(img),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{prompt_id}/image")
def delete_prompt_image(prompt_id: str):
    """删除 prompt 的图片。"""
    try:
        prompt_svc.delete_prompt_image(prompt_id)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True}


# ========== Prompt 图库 ==========


@router.get("/{prompt_id}/gallery")
def list_gallery(prompt_id: str, page: int = 1, page_size: int = 10, variantId: str = None):
    """分页获取 prompt 图库列表。"""
    try:
        result = prompt_svc.list_prompt_gallery(prompt_id, page, page_size, variantId)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, **result}


@router.post("/{prompt_id}/gallery")
async def upload_gallery(prompt_id: str, files: list[UploadFile] = File(...), variantId: str | None = Form(None)):
    """批量上传图片到 prompt 图库。"""
    if len(files) > GALLERY_MAX_FILES:
        raise HTTPException(status_code=400, detail=f"单次最多上传 {GALLERY_MAX_FILES} 张图片")
    file_data = []
    try:
        for file in files:
            suffix = Path(file.filename or "").suffix.lower()
            stem = Path(file.filename or "image").stem
            content = await read_upload_limited(file, IMAGE_MAX_FILE_SIZE)
            file_data.append((stem, suffix, content))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        for file in files:
            await file.close()
    try:
        uploaded = prompt_svc.upload_gallery_images(prompt_id, file_data, variantId)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "uploaded": uploaded, "count": len(uploaded)}


@router.put("/{prompt_id}/gallery/{filename}/variant")
def set_gallery_variant(prompt_id: str, filename: str, body: GalleryVariantUpdate):
    try:
        variant_id = prompt_svc.set_gallery_image_variant(prompt_id, filename, body.variantId)
    except (KeyError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "variantId": variant_id}


@router.get("/{prompt_id}/gallery/{filename}/thumbnail")
def get_gallery_thumbnail(prompt_id: str, filename: str):
    """获取 prompt 图库缩略图。"""
    try:
        fpath = prompt_svc.get_gallery_thumbnail_path(prompt_id, filename)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return FileResponse(
        str(fpath),
        media_type=_image_media_type(fpath),
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{prompt_id}/gallery/{filename}/preview")
def get_gallery_preview(prompt_id: str, filename: str):
    """获取 prompt 图库的 WebP 压缩预览图。"""
    try:
        fpath = prompt_svc.get_gallery_preview_path(prompt_id, filename)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return FileResponse(
        str(fpath),
        media_type=_image_media_type(fpath),
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{prompt_id}/gallery/{filename}")
def get_gallery_image(prompt_id: str, filename: str):
    """获取 prompt 图库中的单张图片。"""
    try:
        fpath = prompt_svc.get_gallery_image_path(prompt_id, filename)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return FileResponse(
        str(fpath),
        media_type=_image_media_type(fpath),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{prompt_id}/gallery/{filename}/cover")
def set_cover_from_gallery(prompt_id: str, filename: str):
    """用效果图库中的一张图片替换封面，并删除旧封面。"""
    try:
        result = prompt_svc.set_cover_from_gallery(prompt_id, filename)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, **result}


@router.delete("/{prompt_id}/gallery/{filename}")
def delete_gallery_image(prompt_id: str, filename: str):
    """删除 prompt 图库中的单张图片。"""
    try:
        prompt_svc.delete_gallery_image(prompt_id, filename)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True}


@router.post("/{prompt_id}/gallery/{filename}/move")
def move_gallery_image(prompt_id: str, filename: str, body: GalleryImageMove):
    """将单张图库图片移动到目标 Prompt，并可关联目标变体。"""
    try:
        moved = prompt_svc.move_gallery_image(prompt_id, filename, body.targetPromptId, body.targetVariantId)
    except (KeyError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except OSError:
        raise HTTPException(status_code=500, detail="移动图片失败，请重试")
    return {"success": True, "image": moved}


@router.post("/{prompt_id}/gallery/move-batch")
def move_gallery_images(prompt_id: str, body: GalleryImagesMove):
    """批量移动图片；单张失败不会掩盖已成功移动的图片。"""
    if not body.filenames or len(body.filenames) > 200 or len(body.filenames) != len(set(body.filenames)):
        raise HTTPException(status_code=400, detail="请选择 1 至 200 张不重复的图片")
    try:
        return prompt_svc.move_gallery_images(prompt_id, body.filenames, body.targetPromptId, body.targetVariantId)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
