"""文章相关业务逻辑。"""

import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

from config import ARTICLE_DIR
from services.storage import atomic_write_bytes, atomic_write_text, mutate_json, path_lock, read_json_file, safe_join, write_json_file


LIBRARY_TEXT_EXTENSIONS = {".txt", ".md"}
LIBRARY_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_LIBRARY_UPLOAD_FILES = 40
MAX_LIBRARY_UPLOAD_BYTES = 8 * 1024 * 1024
_CATEGORY_NAME_LIMIT = 40
# Catalog stats only need a slice. Exact counts are computed when a body is opened.
_CATALOG_SAMPLE_BYTES = 8192


def ensure_article_dir():
    ARTICLE_DIR.mkdir(parents=True, exist_ok=True)


def article_filename(title: str) -> str:
    """将标题转为安全的文件名（添加 .md 后缀）。"""
    safe = re.sub(r'[\\/:*?"<>|]', "_", title.strip())
    if not safe:
        safe = "未命名文章"
    if not safe.endswith(".md"):
        safe += ".md"
    return safe


def _resolve_library_path(relative_path: str, allowed_extensions: set[str]) -> Path:
    """Resolve a library file while preventing traversal outside data/articles."""
    path = safe_join(ARTICLE_DIR, relative_path)
    if path.suffix.lower() not in allowed_extensions:
        raise ValueError("不支持的文件格式")
    if not path.exists() or not path.is_file():
        raise FileNotFoundError("文章资源不存在")
    return path


def _read_library_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    # Keep a damaged legacy byte from making the entire library unavailable.
    return data.decode("utf-8", errors="replace")


def _library_title(path: Path) -> str:
    title = path.stem.replace("_", " ").replace("-", " ")
    return re.sub(r"\b\w", lambda match: match.group(0).upper(), title)


def _estimate_reading(content: str) -> int:
    cjk_count = len(re.findall(r"[\u3400-\u9fff]", content))
    other_words = len(re.findall(r"[A-Za-z0-9]+", re.sub(r"[\u3400-\u9fff]", " ", content)))
    return _reading_minutes(cjk_count, other_words)


def _reading_minutes(cjk_count: float, other_words: float) -> int:
    return max(1, math.floor((cjk_count + 399) / 400) + math.floor((other_words + 219) / 220))


def library_text_stats(content: str) -> tuple[int, int]:
    """Exact character count and reading time for a body already in memory."""
    word_count = len(re.sub(r"\s", "", content))
    return word_count, _estimate_reading(content)


def _decode_sample(data: bytes) -> str:
    """Decode a short byte slice, dropping a trailing partial UTF-8 sequence."""
    for trim in range(4):
        chunk = data if trim == 0 else data[:-trim]
        if not chunk:
            break
        try:
            return chunk.decode("utf-8-sig")
        except UnicodeDecodeError:
            continue
    for encoding in ("gb18030", "utf-16"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _estimate_library_stats(path: Path) -> tuple[int, int, bool]:
    """Return word count, minutes, and whether the figures are scaled from a sample."""
    size = path.stat().st_size
    if size <= 0:
        return 0, 1, False
    if size <= _CATALOG_SAMPLE_BYTES:
        word_count, minutes = library_text_stats(_read_library_text(path))
        return word_count, minutes, False
    with path.open("rb") as handle:
        sample = handle.read(_CATALOG_SAMPLE_BYTES)
    if not sample:
        return 0, 1, False
    text = _decode_sample(sample)
    scale = size / len(sample)
    word_count = max(0, round(len(re.sub(r"\s", "", text)) * scale))
    cjk_count = len(re.findall(r"[\u3400-\u9fff]", text)) * scale
    other_words = len(re.findall(r"[A-Za-z0-9]+", re.sub(r"[\u3400-\u9fff]", " ", text))) * scale
    return word_count, _reading_minutes(cjk_count, other_words), True


def _catalog_file() -> Path:
    return ARTICLE_DIR / "catalog.json"


def _empty_catalog() -> dict:
    return {"categories": [], "entries": {}}


def _normalize_catalog(data: object) -> dict:
    """Keep a stable shape even if the file was edited by hand."""
    if not isinstance(data, dict):
        return _empty_catalog()
    categories = []
    seen = set()
    for item in data.get("categories") or []:
        if not isinstance(item, dict):
            continue
        category_id = str(item.get("id") or "").strip()
        name = " ".join(str(item.get("name") or "").split())
        if not category_id or not name or category_id in seen:
            continue
        seen.add(category_id)
        categories.append({"id": category_id, "name": name[:_CATEGORY_NAME_LIMIT]})
    entries = {}
    raw_entries = data.get("entries")
    if isinstance(raw_entries, dict):
        for key, value in raw_entries.items():
            path = str(key or "").strip().replace("\\", "/")
            if not path or path.startswith("/") or ".." in path.split("/"):
                continue
            if not isinstance(value, dict):
                value = {}
            category_id = str(value.get("categoryId") or "").strip()
            if category_id not in seen:
                category_id = ""
            title = " ".join(str(value.get("title") or "").split())
            cover = str(value.get("cover") or "").strip().replace("\\", "/")
            author = " ".join(str(value.get("author") or "").split())
            entries[path] = {"categoryId": category_id, "title": title[:120], "author": author[:80], "cover": cover}
    return {"categories": categories, "entries": entries}


def read_article_catalog() -> dict:
    return _normalize_catalog(read_json_file(_catalog_file(), _empty_catalog()))


def _category_name(name: str) -> str:
    text = " ".join((name or "").split())
    if not text:
        raise ValueError("分类名称不能为空")
    if len(text) > _CATEGORY_NAME_LIMIT:
        raise ValueError("分类名称过长")
    return text


def _next_category_id(categories: list[dict]) -> str:
    used = {item["id"] for item in categories}
    number = 1
    while f"c{number}" in used:
        number += 1
    return f"c{number}"


def create_category(name: str) -> dict:
    label = _category_name(name)

    def mutate(data: dict) -> dict:
        catalog = _normalize_catalog(data)
        data.clear()
        data.update(catalog)
        if any(item["name"] == label for item in data["categories"]):
            raise ValueError("已有同名分类")
        category = {"id": _next_category_id(data["categories"]), "name": label}
        data["categories"].append(category)
        return category

    return mutate_json(_catalog_file(), _empty_catalog(), mutate)


def rename_category(category_id: str, name: str) -> dict:
    label = _category_name(name)
    target = (category_id or "").strip()

    def mutate(data: dict) -> dict:
        catalog = _normalize_catalog(data)
        data.clear()
        data.update(catalog)
        if any(item["name"] == label and item["id"] != target for item in data["categories"]):
            raise ValueError("已有同名分类")
        for item in data["categories"]:
            if item["id"] == target:
                item["name"] = label
                return item
        raise KeyError("分类不存在")

    try:
        return mutate_json(_catalog_file(), _empty_catalog(), mutate)
    except KeyError as exc:
        raise FileNotFoundError("分类不存在") from exc


def delete_category(category_id: str) -> None:
    target = (category_id or "").strip()

    def mutate(data: dict) -> None:
        catalog = _normalize_catalog(data)
        data.clear()
        data.update(catalog)
        kept = [item for item in data["categories"] if item["id"] != target]
        if len(kept) == len(data["categories"]):
            raise KeyError("分类不存在")
        data["categories"] = kept
        for entry in data["entries"].values():
            if entry["categoryId"] == target:
                entry["categoryId"] = ""

    try:
        mutate_json(_catalog_file(), _empty_catalog(), mutate)
    except KeyError as exc:
        raise FileNotFoundError("分类不存在") from exc


def set_article_entry(article_path: str, *, category_id: str | None = None, title: str | None = None, author: str | None = None) -> dict:
    """Attach logical category and optional title. The text file stays where it is."""
    path = _resolve_library_path(article_path, LIBRARY_TEXT_EXTENSIONS)
    key = path.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()
    chosen = None if category_id is None else category_id.strip()
    chosen_title = None if title is None else " ".join(title.split())
    if title is not None and (not chosen_title or len(chosen_title) > 120):
        raise ValueError("标题不能为空，且最多 120 个字符")
    if author is not None and len(" ".join(author.split())) > 80:
        raise ValueError("作者最多 80 个字符")

    def mutate(data: dict) -> dict:
        catalog = _normalize_catalog(data)
        data.clear()
        data.update(catalog)
        if chosen and chosen not in {item["id"] for item in data["categories"]}:
            raise ValueError("分类不存在")
        entry = data["entries"].setdefault(key, {"categoryId": "", "title": "", "cover": ""})
        if chosen is not None:
            entry["categoryId"] = chosen
        if chosen_title is not None:
            entry["title"] = chosen_title[:120]
        if author is not None:
            entry["author"] = " ".join(author.split())[:80]
        return {"path": key, **entry}

    return mutate_json(_catalog_file(), _empty_catalog(), mutate)


def forget_article_entry(article_path: str) -> None:
    key = article_path.replace("\\", "/").strip()
    if not _catalog_file().is_file():
        return

    def mutate(data: dict) -> None:
        catalog = _normalize_catalog(data)
        data.clear()
        data.update(catalog)
        data["entries"].pop(key, None)

    mutate_json(_catalog_file(), _empty_catalog(), mutate)


def _catalog_cover(article_path: Path, cover_value: str) -> Path | None:
    if not cover_value or cover_value.startswith("/") or ".." in cover_value.split("/"):
        return None
    candidate = (ARTICLE_DIR / cover_value).resolve()
    try:
        candidate.relative_to(ARTICLE_DIR.resolve())
    except ValueError:
        return None
    if candidate.is_file() and candidate.suffix.lower() in LIBRARY_IMAGE_EXTENSIONS:
        return candidate
    return None


def _find_library_cover(article_path: Path) -> Path | None:
    candidates = []
    for extension in LIBRARY_IMAGE_EXTENSIONS:
        candidates.append(article_path.with_suffix(extension))
        candidates.append(ARTICLE_DIR / "images" / f"{article_path.stem}{extension}")
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def _iter_library_text_files():
    """Library text files, excluding the translation cache directory."""
    ensure_article_dir()
    skipped = (ARTICLE_DIR / "translations").resolve()
    for path in ARTICLE_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in LIBRARY_TEXT_EXTENSIONS:
            continue
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if resolved == skipped or skipped in resolved.parents:
            continue
        yield path


def list_library_articles() -> list[dict]:
    """List articles using file size and a short sample, not every full body."""
    ensure_article_dir()
    catalog = read_article_catalog()
    names = {item["id"]: item["name"] for item in catalog["categories"]}
    articles = []
    for path in _iter_library_text_files():
        relative_path = path.relative_to(ARTICLE_DIR).as_posix()
        entry = catalog["entries"].get(relative_path) or {}
        word_count, reading_minutes, stats_estimated = _estimate_library_stats(path)
        cover = _catalog_cover(path, entry.get("cover") or "") or _find_library_cover(path)
        image_path = cover.relative_to(ARTICLE_DIR).as_posix() if cover else None
        title = entry.get("title") or _library_title(path)
        folder = relative_path.rsplit("/", 1)[0] if "/" in relative_path else ""
        category_id = entry.get("categoryId") or ""
        category_name = names.get(category_id, "")
        articles.append({
            "name": path.name,
            "title": title,
            "author": entry.get("author") or "",
            "path": relative_path,
            "folder": folder,
            "categoryId": category_id,
            "categoryName": category_name,
            "mtime": path.stat().st_mtime,
            "imagePath": image_path,
            "wordCount": word_count,
            "readingMinutes": reading_minutes,
            "statsEstimated": stats_estimated,
            "searchText": f"{title} {path.name} {relative_path} {folder} {category_name} {entry.get('author', '')}".lower(),
        })
    articles.sort(key=lambda article: article["title"])
    return articles


def search_library_articles(query: str, limit: int = 100) -> list[dict]:
    """Find title and body matches. Bodies are read only for this request, not for the catalog."""
    needle = " ".join((query or "").split()).casefold()
    if not needle:
        return []
    needle = needle[:80]
    ensure_article_dir()
    catalog = read_article_catalog()
    names = {item["id"]: item["name"] for item in catalog["categories"]}
    meta_hits = []
    body_hits = []
    for path in _iter_library_text_files():
        relative_path = path.relative_to(ARTICLE_DIR).as_posix()
        entry = catalog["entries"].get(relative_path) or {}
        title = entry.get("title") or _library_title(path)
        folder = relative_path.rsplit("/", 1)[0] if "/" in relative_path else ""
        category_name = names.get(entry.get("categoryId") or "", "")
        meta = f"{title}\n{path.name}\n{relative_path}\n{folder}\n{category_name}\n{entry.get('author', '')}".casefold()
        if needle in meta:
            meta_hits.append({"path": relative_path, "snippet": ""})
            continue
        text = _read_library_text(path)
        index = text.casefold().find(needle)
        if index < 0:
            continue
        start = max(0, index - 24)
        snippet = " ".join(text[start:index + len(needle) + 48].split())
        body_hits.append({"path": relative_path, "snippet": snippet})
    return (meta_hits + body_hits)[:limit]


def read_library_article(article_path: str) -> str:
    path = _resolve_library_path(article_path, LIBRARY_TEXT_EXTENSIONS)
    return _read_library_text(path)


def get_library_media_path(media_path: str) -> Path:
    return _resolve_library_path(media_path, LIBRARY_IMAGE_EXTENSIONS)


def list_articles() -> list[dict]:
    """获取文章列表，按修改时间倒序。"""
    ensure_article_dir()
    articles = []
    for f in ARTICLE_DIR.iterdir():
        if f.is_file() and f.suffix.lower() == ".md":
            stat = f.stat()
            articles.append({
                "name": f.name,
                "title": f.stem,
                "size": stat.st_size,
                "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "ctime": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            })
    articles.sort(key=lambda a: a["mtime"], reverse=True)
    return articles


def _upload_parts(filename: str) -> tuple[str, str]:
    raw = re.sub(r"[\x00-\x1f]", "", (filename or "").replace("\\", "/").split("/")[-1].strip())
    suffix = Path(raw).suffix.lower()
    allowed = LIBRARY_TEXT_EXTENSIONS | LIBRARY_IMAGE_EXTENSIONS
    if suffix not in allowed:
        suffix = ""
    stem = Path(raw).stem if suffix else raw
    stem = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*]', "_", stem).strip().strip("."))
    return (stem[:80] or "未命名文章"), suffix


def _decode_uploaded_text(data: bytes) -> str | None:
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return None


def _allocate_upload_path(stem: str, suffix: str) -> tuple[Path, bool]:
    ensure_article_dir()
    plain = safe_join(ARTICLE_DIR, f"{stem}{suffix}")
    if not plain.exists():
        return plain, False
    for number in range(2, 1000):
        candidate = safe_join(ARTICLE_DIR, f"{stem} {number}{suffix}")
        if not candidate.exists():
            return candidate, True
    raise ValueError("同名文件过多")


def _replace_article_cover(article_path: Path, suffix: str, data: bytes) -> str:
    root = ARTICLE_DIR.resolve()
    article = article_path.resolve()
    destination = article.with_suffix(suffix)
    if destination.suffix.lower() not in LIBRARY_IMAGE_EXTENSIONS:
        raise ValueError("不支持的封面格式")
    safe_join(root, destination.relative_to(root).as_posix())
    atomic_write_bytes(destination, data)
    for extension in LIBRARY_IMAGE_EXTENSIONS:
        other = article.with_suffix(extension)
        if other != destination and other.is_file():
            other.unlink()
    return destination.relative_to(root).as_posix()


def library_text_exists(relative_path: str) -> bool:
    try:
        _resolve_library_path(relative_path, LIBRARY_TEXT_EXTENSIONS)
    except (OSError, ValueError, FileNotFoundError):
        return False
    return True


def _reading_data(file):
    if not file.exists():
        return {"favorites": {}, "progress": {}, "recent": []}
    data = read_json_file(file, None)
    if not isinstance(data, dict) or not all(isinstance(data.get(k), t) for k, t in
            (("favorites", dict), ("progress", dict), ("recent", list))):
        raise OSError("阅读记录无法读取，已停止写入")
    return data


def reading_state(change=None):
    file = ARTICLE_DIR / "reading.json"
    with path_lock(file):
        data = _reading_data(file)
        if change is not None:
            paths = set(change.favorites) | set(change.progress) | set(change.recent) | set(change.finished)
            valid = {path for path in paths if library_text_exists(path)}
            for path, favorite in change.favorites.items():
                if path in valid and (not change.legacy or path not in data["favorites"]):
                    data["favorites"][path] = favorite
            for path, point in change.progress.items():
                if path not in valid or (change.legacy and path in data["progress"]):
                    continue
                old = data["progress"].get(path, {})
                saved = point.model_dump(exclude_none=True)
                saved["furthest"] = max(point.position, point.furthest, old.get("furthest", 0))
                saved["furthestAnchor"] = max(point.anchor or 0, point.furthestAnchor or 0, old.get("furthestAnchor", 0))
                data["progress"][path] = saved
            for path in valid.intersection(change.finished):
                data["progress"].setdefault(path, {"position": 0})["furthest"] = 100
            recent = [p for p in change.recent if p in valid]
            order = data["recent"] + recent if change.legacy else recent + data["recent"]
            data["recent"] = list(dict.fromkeys(order))[:100]
            write_json_file(file, data)
        state = {**data, "favorites": [p for p, active in data["favorites"].items() if active]}
        state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
        return state


def move_reading(path, destination=None):
    file = ARTICLE_DIR / "reading.json"
    with path_lock(file):
        if not file.exists():
            return
        data = _reading_data(file)
        for field in ("favorites", "progress"):
            records = data[field]
            if path in records:
                value = records.pop(path)
                if destination:
                    records[destination] = value
        recent = (destination if p == path else p for p in data["recent"])
        data["recent"] = list(dict.fromkeys(p for p in recent if p))
        write_json_file(file, data)


def last_read_article():
    file = ARTICLE_DIR / "reading.json"
    with path_lock(file):
        data = _reading_data(file)
    for path in data["recent"]:
        if library_text_exists(path):
            entry = read_article_catalog()["entries"].get(path, {})
            return {"path": path, "title": entry.get("title") or _library_title(ARTICLE_DIR / path),
                    "progress": round(data["progress"].get(path, {}).get("furthest", 0))}
    return None


def save_library_markdown(title: str, text: str, cover: tuple[str, bytes] | None = None) -> dict:
    """Write one Markdown article under the library root. An existing name gets a " 2" suffix."""
    stem, _suffix = _upload_parts(f"{title}.md")
    path, renamed = _allocate_upload_path(stem, ".md")
    atomic_write_text(path, text if text.endswith("\n") else f"{text}\n")
    cover_path = None
    if cover:
        suffix, data = cover
        cover_path = _replace_article_cover(path, suffix, data)
    relative = path.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()
    return {"path": relative, "title": path.stem, "renamed": renamed, "cover": cover_path}


def import_library_uploads(files: list[tuple[str, bytes]], metadata: dict | None = None) -> dict:
    """Save text uploads into the library root. Matching images become covers and never replace an article."""
    if not files:
        raise ValueError("没有选择文件")
    if len(files) > MAX_LIBRARY_UPLOAD_FILES:
        raise ValueError(f"一次最多上传 {MAX_LIBRARY_UPLOAD_FILES} 个文件")
    # Validate the entire metadata payload before writing any file.
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        raise ValueError("文章信息格式不正确")
    category_ids = {item["id"] for item in read_article_catalog()["categories"]}
    normalized = {}
    for filename, values in metadata.items():
        if not isinstance(values, dict):
            raise ValueError("文章信息格式不正确")
        entry = {}
        for field, limit in [("title", 120), ("author", 80), ("categoryId", 80)]:
            value = values.get(field, "")
            if not isinstance(value, str):
                raise ValueError("文章信息必须是文本")
            value = " ".join(value.split())
            if len(value) > limit:
                raise ValueError(f"{filename}：{'标题' if field == 'title' else '作者' if field == 'author' else '类目'}过长")
            entry[field] = value
        if entry["categoryId"] and entry["categoryId"] not in category_ids:
            raise ValueError("类目不存在，请刷新后重新选择")
        normalized[filename] = entry
    text_names = [name for name, _ in files if _upload_parts(name)[1] in LIBRARY_TEXT_EXTENSIONS]
    if metadata and len(text_names) != len(set(text_names)):
        raise ValueError("请勿上传文件名完全相同的多篇文章")
    texts = []
    images = []
    skipped = []
    for original_name, data in files:
        if len(data) > MAX_LIBRARY_UPLOAD_BYTES:
            skipped.append({"name": Path(original_name or "").name or "未命名文件", "reason": "文件过大，上限 8MB"})
            continue
        stem, suffix = _upload_parts(original_name)
        display = f"{stem}{suffix}" if suffix else (Path(original_name or "").name or stem)
        if suffix in LIBRARY_TEXT_EXTENSIONS:
            if not data.strip():
                skipped.append({"name": display, "reason": "文件是空的"})
                continue
            text = _decode_uploaded_text(data)
            if text is None:
                skipped.append({"name": display, "reason": "无法识别文件编码"})
                continue
            texts.append({"stem": stem, "suffix": suffix, "text": text, "name": display, "originalName": original_name})
        elif suffix in LIBRARY_IMAGE_EXTENSIONS:
            if not data:
                skipped.append({"name": display, "reason": "文件是空的"})
                continue
            images.append({"stem": stem, "suffix": suffix, "data": data, "name": display, "originalName": original_name})
        else:
            skipped.append({"name": display, "reason": "只支持 TXT、Markdown 和封面图片"})

    saved = []
    renamed = []
    new_by_stem: dict[str, Path] = {}
    for item in texts:
        path, was_renamed = _allocate_upload_path(item["stem"], item["suffix"])
        atomic_write_text(path, item["text"])
        relative = path.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()
        details = normalized.get(item["originalName"])
        if details is not None:
            set_article_entry(relative, category_id=details["categoryId"], title=details["title"] or None, author=details["author"])
        saved.append({"path": relative, "name": path.name, "originalName": item["originalName"]})
        if was_renamed:
            renamed.append({"from": item["name"], "to": path.name})
        new_by_stem.setdefault(item["stem"].casefold(), path)

    covers = []
    for image in images:
        target = new_by_stem.get(image["stem"].casefold())
        if target is None:
            matches = [path for path in _iter_library_text_files() if path.stem.casefold() == image["stem"].casefold()]
            if len(matches) == 1:
                target = matches[0]
            elif len(matches) > 1:
                skipped.append({"name": image["name"], "reason": "有多篇同名文章，无法确定封面"})
                continue
            else:
                skipped.append({"name": image["name"], "reason": "没有同名文章，封面未保存"})
                continue
        covers.append({"originalName": image["originalName"], "path": _replace_article_cover(target, image["suffix"], image["data"]), "article": target.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()})
    return {"saved": saved, "renamed": renamed, "covers": covers, "skipped": skipped}


def create_article(title: str, content: str = "") -> dict:
    """新建文章，返回文章信息字典。文件已存在时抛出 FileExistsError。"""
    ensure_article_dir()
    fname = article_filename(title)
    fpath = safe_join(ARTICLE_DIR, fname)
    if fpath.exists():
        raise FileExistsError(f"文章「{fname}」已存在")
    fpath.write_text(content, encoding="utf-8")
    stat = fpath.stat()
    return {
        "name": fname,
        "title": fpath.stem,
        "size": stat.st_size,
        "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "ctime": datetime.fromtimestamp(stat.st_ctime).isoformat(),
    }


def read_article(article_name: str) -> tuple[str, str]:
    """读取文章内容，返回 (content, article_name)。不存在时抛出 FileNotFoundError。"""
    fpath = _resolve_library_path(article_name, LIBRARY_TEXT_EXTENSIONS)
    content = fpath.read_text(encoding="utf-8")
    return content, article_name


def update_article(article_name: str, title=None, content=None, new_title=None) -> dict:
    """更新文章内容或标题，返回文章信息字典。"""
    fpath = _resolve_library_path(article_name, LIBRARY_TEXT_EXTENSIONS)

    # 如果提供了新标题，先重命名
    if new_title is not None:
        new_fname = article_filename(new_title)
        new_path = safe_join(ARTICLE_DIR, new_fname)
        if new_path.exists() and new_path != fpath:
            raise FileExistsError(f"文章「{new_fname}」已存在")
        fpath.rename(new_path)
        move_reading(fpath.relative_to(ARTICLE_DIR.resolve()).as_posix(), new_fname)
        fpath = new_path

    # 写入内容
    if content is not None:
        fpath.write_text(content, encoding="utf-8")

    stat = fpath.stat()
    return {
        "name": fpath.name,
        "title": fpath.stem,
        "size": stat.st_size,
        "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "ctime": datetime.fromtimestamp(stat.st_ctime).isoformat(),
    }


def delete_article(article_name: str):
    """删除文章。不存在时抛出 FileNotFoundError。"""
    fpath = _resolve_library_path(article_name, LIBRARY_TEXT_EXTENSIONS)
    fpath.unlink()
    move_reading(fpath.relative_to(ARTICLE_DIR.resolve()).as_posix())


def update_library_article(article_path: str, content: str):
    """Replace text atomically, retaining the original path and cover association."""
    import os
    import tempfile
    from services.storage import path_lock
    path = _resolve_library_path(article_path, LIBRARY_TEXT_EXTENSIONS)
    with path_lock(path):
        if not path.is_file():
            raise FileNotFoundError("文章不存在")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()


def delete_library_article(article_path: str):
    """Delete the article and the cover used by its library entry."""
    from services.storage import path_lock
    path = _resolve_library_path(article_path, LIBRARY_TEXT_EXTENSIONS)
    with path_lock(path):
        cover = _find_library_cover(path)
        if cover is not None:
            # Apply the same root/extension checks as the media endpoint.
            cover = _resolve_library_path(
                cover.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix(), LIBRARY_IMAGE_EXTENSIONS
            )
            cover.unlink()
        relative = path.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()
        path.unlink()
    forget_article_entry(relative)
    move_reading(relative)
    from services.article_translate import delete_cached_translation
    delete_cached_translation(relative)
