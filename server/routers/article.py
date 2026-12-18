"""文章相关路由。"""

import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from services.storage import read_upload_limited
from models.article import ReadingChange

from models.article import ArticleCreate, ArticleUpdate, CategoryCreate, CategoryRename, LibraryContentUpdate, LibraryEntryUpdate, TranslationStart, TranslationDraftUpdate
from services import article as article_svc
from services.article_translate import TranslationError, cancel_translation, snapshot, start_translation, save_translation_draft

router = APIRouter(prefix="/api/articles", tags=["文章"])


@router.get("")
def list_articles():
    """获取文章列表，按修改时间倒序。"""
    return {"success": True, "articles": article_svc.list_articles()}


@router.post("")
def create_article(body: ArticleCreate):
    """新建文章。"""
    try:
        a = article_svc.create_article(body.title, body.content)
    except FileExistsError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"success": True, "article": a}


@router.get("/library/reading")
def get_reading(revision: str = ""):
    state = article_svc.reading_state()
    return {"revision": revision} if revision == state["revision"] else state


@router.put("/library/reading")
def update_reading(body: ReadingChange):
    return article_svc.reading_state(body)


@router.get("/library/search")
def search_article_library(q: str = ""):
    """Search titles immediately and article bodies on demand."""
    try:
        matches = article_svc.search_library_articles(q)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "matches": matches}


@router.post("/library/upload")
async def upload_article_library(files: list[UploadFile] = File(...), metadata: str = Form("{}")):
    """Import TXT or Markdown into the library. A same-name image is stored as its cover."""
    if not files:
        raise HTTPException(status_code=400, detail="没有选择文件")
    if len(files) > article_svc.MAX_LIBRARY_UPLOAD_FILES:
        raise HTTPException(status_code=400, detail=f"一次最多上传 {article_svc.MAX_LIBRARY_UPLOAD_FILES} 个文件")
    try:
        details = json.loads(metadata)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="文章信息格式不正确") from exc
    if not isinstance(details, dict):
        raise HTTPException(status_code=400, detail="文章信息格式不正确")
    payload = []
    skipped = []
    for upload in files:
        name = upload.filename or ""
        try:
            payload.append((name, await read_upload_limited(upload, article_svc.MAX_LIBRARY_UPLOAD_BYTES)))
        except ValueError as exc:
            skipped.append({"name": name or "未命名文件", "reason": str(exc)})
    try:
        result = article_svc.import_library_uploads(payload, metadata=details) if payload else {"saved": [], "renamed": [], "covers": [], "skipped": []}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    result["skipped"] = skipped + result["skipped"]
    return {"success": True, **result}


@router.get("/library/catalog")
def list_article_library():
    """Return article metadata; bodies and covers are fetched only when needed."""
    try:
        articles = article_svc.list_library_articles()
        categories = article_svc.read_article_catalog()["categories"]
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "categories": categories, "articles": articles}


@router.post("/library/categories")
def create_article_category(body: CategoryCreate):
    try:
        category = article_svc.create_category(body.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"success": True, "category": category, "categories": article_svc.read_article_catalog()["categories"]}


@router.patch("/library/categories/{category_id}")
def rename_article_category(category_id: str, body: CategoryRename):
    try:
        category = article_svc.rename_category(category_id, body.name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "category": category, "categories": article_svc.read_article_catalog()["categories"]}


@router.delete("/library/categories/{category_id}")
def delete_article_category(category_id: str):
    try:
        article_svc.delete_category(category_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True, "categories": article_svc.read_article_catalog()["categories"]}


@router.put("/library/entry/{article_path:path}")
def update_article_entry(article_path: str, body: LibraryEntryUpdate):
    try:
        entry = article_svc.set_article_entry(article_path, category_id=body.categoryId, title=body.title, author=body.author)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "entry": entry}


@router.get("/library/translation/{article_path:path}")
def read_article_translation(article_path: str):
    try:
        return snapshot(article_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/library/translation/{article_path:path}")
async def create_article_translation(article_path: str, body: TranslationStart):
    try:
        job = await start_translation(article_path, body.targetLang, body.consent, force=body.force)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TranslationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "job": job}


@router.put("/library/translation/{article_path:path}")
def update_article_translation(article_path: str, body: TranslationDraftUpdate):
    try:
        return save_translation_draft(article_path, body.content, body.targetLang, body.sourceHash, body.revision)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TranslationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="译文保存失败，请重试") from exc


@router.delete("/library/translation/{article_path:path}")
async def stop_article_translation(article_path: str):
    try:
        job = await cancel_translation(article_path)
    except TranslationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {"success": True, "job": job}


@router.get("/library/content/{article_path:path}")
def read_article_library_content(article_path: str):
    try:
        content = article_svc.read_library_article(article_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "path": article_path, "content": content}


@router.put("/library/content/{article_path:path}")
def update_library_content(article_path: str, body: LibraryContentUpdate):
    try:
        article_svc.update_library_article(article_path, body.content)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True}


@router.delete("/library/content/{article_path:path}")
def delete_library_content(article_path: str):
    try:
        article_svc.delete_library_article(article_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True}


@router.get("/library/media/{media_path:path}")
def read_article_library_media(media_path: str):
    try:
        path = article_svc.get_library_media_path(media_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(
        str(path),
        headers={
            "Cache-Control": "private, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{article_name:path}")
def read_article(article_name: str):
    """读取文章内容。"""
    try:
        content, name = article_svc.read_article(article_name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "name": name, "content": content}


@router.put("/{article_name:path}")
def update_article(article_name: str, body: ArticleUpdate):
    """更新文章内容或标题。"""
    try:
        a = article_svc.update_article(
            article_name,
            title=body.title,
            content=body.content,
            new_title=getattr(body, "newTitle", None),
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileExistsError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"success": True, "article": a}


@router.delete("/{article_name:path}")
def delete_article(article_name: str):
    """删除文章。"""
    try:
        article_svc.delete_article(article_name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True}
