"""Cross-module keyword search over local media, RSS, Quest, and Booklight."""

from __future__ import annotations

import sqlite3
from urllib.parse import urlencode

from config import NOVEL_DIR, PROJECT_ROOT, RSS_CACHE_FILE
from services.storage import read_json_file

PER_TYPE_LIMIT = 8
MAX_QUERY_LENGTH = 120
ARTICLE_BODY_LIMIT = 8000
SNIPPET_RADIUS = 42

TYPE_META = {
    "video": {"label": "视频", "hrefBase": "/video"},
    "audio": {"label": "音频", "hrefBase": "/audio"},
    "image": {"label": "图片", "hrefBase": "/images"},
    "article": {"label": "文章", "hrefBase": "/articles"},
    "rss": {"label": "信息聚合", "hrefBase": "/rss"},
    "prompt": {"label": "Prompt", "hrefBase": "/prompts"},
    "bookmark": {"label": "链接收藏", "hrefBase": "/bookmarks"},
    "quiz": {"label": "视频问答", "hrefBase": "/video-quiz"},
    "task": {"label": "任务", "hrefBase": "/plan-todo/tasks"},
    "book": {"label": "书房", "hrefBase": "/booklight"},
    "novel": {"label": "小说", "hrefBase": "/novel"},
}

DEFAULT_TYPES = tuple(TYPE_META.keys())


def _haystack(*parts: object) -> str:
    return " ".join(str(part or "") for part in parts).casefold()


def score_match(query: str, title: str, extra: str = "") -> int:
    needle = (query or "").strip().casefold()
    if not needle:
        return 0
    title_text = (title or "").casefold()
    extra_text = (extra or "").casefold()
    if title_text == needle:
        return 100
    if title_text.startswith(needle):
        return 86
    if needle in title_text:
        return 72
    tokens = [token for token in needle.split() if token]
    if tokens and all(token in title_text for token in tokens):
        return 64
    if needle in extra_text:
        return 40
    if tokens and all(token in title_text or token in extra_text for token in tokens):
        return 28
    return 0


def make_snippet(text: str, query: str, limit: int = 140) -> str:
    compact = " ".join((text or "").split())
    if not compact:
        return ""
    needle = (query or "").strip()
    lowered = compact.casefold()
    index = lowered.find(needle.casefold()) if needle else -1
    if index < 0:
        return compact[:limit]
    start = max(0, index - SNIPPET_RADIUS)
    end = min(len(compact), index + len(needle) + SNIPPET_RADIUS)
    snippet = compact[start:end]
    prefix = "…" if start else ""
    suffix = "…" if end < len(compact) else ""
    return f"{prefix}{snippet}{suffix}"[:limit]


def _href(path: str, **params: object) -> str:
    query = urlencode({key: value for key, value in params.items() if value not in (None, "")}, doseq=True)
    return f"{path}?{query}" if query else path


def _hit(kind: str, item_id: str, title: str, query: str, extra: str, subtitle: str, href: str, score: int) -> dict:
    return {
        "type": kind,
        "typeLabel": TYPE_META[kind]["label"],
        "id": item_id,
        "title": title or "未命名",
        "subtitle": subtitle,
        "snippet": make_snippet(f"{title} {extra}", query),
        "href": href,
        "score": score,
    }


def _collect(kind: str, query: str, limit: int, rows: list[tuple]) -> list[dict]:
    scored: list[dict] = []
    for item_id, title, extra, subtitle, href in rows:
        points = score_match(query, title, extra)
        if points:
            scored.append(_hit(kind, str(item_id), str(title or ""), query, extra, subtitle, href, points))
    scored.sort(key=lambda row: (-row["score"], row["title"]))
    return scored[:limit]


def _search_videos(query: str, limit: int) -> list[dict]:
    from services.video import read_video_info

    rows = []
    for video in read_video_info().get("videos", []):
        title = video.get("title") or video.get("fileName") or ""
        extra = f"{video.get('author') or ''} {video.get('fileName') or ''}"
        file_name = video.get("fileName") or ""
        rows.append((file_name, title, extra, video.get("author") or "视频", _href("/video", q=query, file=file_name)))
    return _collect("video", query, limit, rows)


def _search_audios(query: str, limit: int) -> list[dict]:
    from services.audio import read_audio_info

    rows = []
    for audio in read_audio_info().get("audios", []):
        title = audio.get("title") or audio.get("fileName") or ""
        extra = f"{audio.get('author') or ''} {audio.get('fileName') or ''}"
        extra += " " + " ".join([audio.get("category") or "", *audio.get("tags", [])])
        file_name = audio.get("fileName") or ""
        rows.append((file_name, title, extra, audio.get("author") or "音频", _href("/audio", q=query, file=file_name)))
    return _collect("audio", query, limit, rows)


def _search_images(query: str, limit: int) -> list[dict]:
    from services.image import list_folders, list_images

    folders = {folder["id"]: folder.get("name") or "未分类" for folder in list_folders()}
    rows = []
    for image in list_images():
        title = image.get("title") or image.get("originalName") or image.get("fileName") or ""
        extra = f"{image.get('description') or ''} {image.get('originalName') or ''} {image.get('fileName') or ''}"
        folder = folders.get(image.get("folderId"), "图片")
        rows.append((image["id"], title, extra, folder, _href("/images", q=query, folder=image.get("folderId"), id=image["id"])))
    return _collect("image", query, limit, rows)


def _search_articles(query: str, limit: int) -> list[dict]:
    from services.article import ARTICLE_DIR, LIBRARY_TEXT_EXTENSIONS, _library_title, _read_library_text, ensure_article_dir

    ensure_article_dir()
    rows = []
    for path in ARTICLE_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in LIBRARY_TEXT_EXTENSIONS:
            continue
        relative = path.relative_to(ARTICLE_DIR).as_posix()
        title = _library_title(path)
        body = _read_library_text(path)[:ARTICLE_BODY_LIMIT]
        extra = f"{path.name} {relative} {body}"
        rows.append((relative, title, extra, "文章", _href("/articles", q=query, path=relative)))
    return _collect("article", query, limit, rows)


def _search_rss(query: str, limit: int) -> list[dict]:
    state = read_json_file(RSS_CACHE_FILE, {"items": []})
    rows = []
    for item in state.get("items") or []:
        if not isinstance(item, dict):
            continue
        title = item.get("title") or "无标题"
        extra = f"{item.get('summary') or ''} {item.get('author') or ''} {item.get('feedName') or ''}"
        item_id = item.get("id") or ""
        rows.append((item_id, title, extra, item.get("feedName") or "RSS", _href("/rss", q=query, item=item_id)))
    return _collect("rss", query, limit, rows)


def _search_prompts(query: str, limit: int) -> list[dict]:
    from services.prompt import list_categories, list_prompts

    categories = {category["id"]: category.get("name") or "未分类" for category in list_categories()}
    rows = []
    for prompt in list_prompts():
        title = prompt.get("title") or "未命名 Prompt"
        extra = f"{prompt.get('description') or ''} {prompt.get('content') or ''}"
        subtitle = categories.get(prompt.get("categoryId"), "Prompt")
        rows.append((prompt["id"], title, extra, subtitle, _href("/prompts", q=query, id=prompt["id"])))
    return _collect("prompt", query, limit, rows)


def _search_bookmarks(query: str, limit: int) -> list[dict]:
    from services.bookmark import read_bookmark_state

    state = read_bookmark_state()
    folders = {folder.get("id"): folder.get("name") or "未分类" for folder in state.get("folders") or []}
    tags = {tag.get("id"): tag.get("name") or "" for tag in state.get("tags") or []}
    rows = []
    for bookmark in state.get("bookmarks") or []:
        tag_names = " ".join(tags.get(tag_id, "") for tag_id in bookmark.get("tagIds") or [])
        title = bookmark.get("title") or bookmark.get("url") or "未命名链接"
        extra = f"{bookmark.get('url') or ''} {bookmark.get('description') or ''} {bookmark.get('note') or ''} {tag_names}"
        subtitle = folders.get(bookmark.get("folderId"), "链接收藏")
        rows.append((bookmark.get("id"), title, extra, subtitle, _href("/bookmarks", q=query, id=bookmark.get("id"))))
    return _collect("bookmark", query, limit, rows)


def _search_quizzes(query: str, limit: int) -> list[dict]:
    from services.video_quiz import list_quizzes

    rows = []
    for quiz in list_quizzes().get("quizzes", []):
        title = quiz.get("title") or "未命名题库"
        extra = quiz.get("topic") or ""
        rows.append((quiz["id"], title, extra, extra or "视频问答", _href("/video-quiz", quiz=quiz["id"])))
    return _collect("quiz", query, limit, rows)


def _search_tasks(query: str, limit: int) -> list[dict]:
    from quest.config import get_settings
    from quest.repository import FileRepository
    from quest.services import QuestService

    settings = get_settings()
    service = QuestService(FileRepository(settings.data_dir, settings.backup_limit))
    rows = []
    for task in service.list_tasks(search=query):
        title = task.title
        extra = task.note or ""
        subtitle = {"daily": "每日任务", "todo": "一次任务", "habit": "习惯"}.get(task.type.value if hasattr(task.type, "value") else str(task.type), "任务")
        rows.append((task.id, title, extra, subtitle, _href("/plan-todo/tasks", q=query, id=task.id)))
    return _collect("task", query, limit, rows)


def _search_books(query: str, limit: int) -> list[dict]:
    db_path = PROJECT_ROOT / "data" / "booklight" / "booklight.db"
    if not db_path.exists():
        return []
    needle = f"%{query.strip()}%"
    try:
        with sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT id, title, author, category, description
                FROM books
                WHERE title LIKE ? OR ifnull(author, '') LIKE ? OR ifnull(description, '') LIKE ?
                LIMIT 80
                """,
                (needle, needle, needle),
            ).fetchall()
    except sqlite3.Error:
        return []
    mapped = []
    for row in rows:
        title = row["title"] or "未命名书籍"
        extra = f"{row['author'] or ''} {row['description'] or ''}"
        subtitle = row["author"] or row["category"] or "书房"
        mapped.append((row["id"], title, extra, subtitle, f"/booklight/book/{row['id']}"))
    return _collect("book", query, limit, mapped)


def _search_novels(query: str, limit: int) -> list[dict]:
    db_path = NOVEL_DIR / "novels.db"
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            projects = connection.execute(
                "SELECT id, title, genre, premise FROM projects"
            ).fetchall()
            chapters = connection.execute(
                """
                SELECT
                    chapters.id,
                    chapters.title,
                    chapters.summary,
                    chapters.notes,
                    chapters.body_path,
                    chapters.order_index,
                    chapters.project_id,
                    projects.title AS project_title
                FROM chapters
                JOIN projects ON projects.id = chapters.project_id
                """
            ).fetchall()
    except sqlite3.Error:
        return []
    rows = []
    for project in projects:
        extra = f"{project['premise'] or ''} {project['genre'] or ''}"
        subtitle = project["genre"] or "小说"
        rows.append((project["id"], project["title"] or "未命名小说", extra, subtitle, f"/novel/{project['id']}"))
    for chapter in chapters:
        body = ""
        relative = chapter["body_path"] or ""
        path = NOVEL_DIR / chapter["project_id"] / relative
        if path.is_file():
            try:
                body = path.read_text(encoding="utf-8")[:ARTICLE_BODY_LIMIT]
            except OSError:
                body = ""
        extra = f"{chapter['summary'] or ''} {chapter['notes'] or ''} {body} {chapter['project_title'] or ''}"
        order = int(chapter["order_index"] or 0) + 1
        subtitle = f"{chapter['project_title'] or '小说'} · 第{order}章"
        href = f"/novel/{chapter['project_id']}/write/{chapter['id']}"
        rows.append((chapter["id"], chapter["title"] or "未命名章节", extra, subtitle, href))
    return _collect("novel", query, limit, rows)


_SEARCHERS = {
    "video": _search_videos,
    "audio": _search_audios,
    "image": _search_images,
    "article": _search_articles,
    "rss": _search_rss,
    "prompt": _search_prompts,
    "bookmark": _search_bookmarks,
    "quiz": _search_quizzes,
    "task": _search_tasks,
    "book": _search_books,
    "novel": _search_novels,
}


def search(query: str, types: list[str] | None = None, per_type: int = PER_TYPE_LIMIT) -> dict:
    needle = " ".join((query or "").strip().split())[:MAX_QUERY_LENGTH]
    wanted = [item for item in (types or DEFAULT_TYPES) if item in _SEARCHERS]
    if not wanted:
        wanted = list(DEFAULT_TYPES)
    groups = []
    items: list[dict] = []
    if needle:
        for kind in wanted:
            try:
                hits = _SEARCHERS[kind](needle, max(1, min(per_type, 20)))
            except Exception:
                hits = []
            groups.append({"type": kind, "label": TYPE_META[kind]["label"], "total": len(hits), "items": hits})
            items.extend(hits)
        items.sort(key=lambda row: (-row["score"], row["typeLabel"], row["title"]))
    else:
        groups = [{"type": kind, "label": TYPE_META[kind]["label"], "total": 0, "items": []} for kind in wanted]
    return {
        "query": needle,
        "total": len(items),
        "items": items,
        "groups": [group for group in groups if group["items"] or not needle],
    }
