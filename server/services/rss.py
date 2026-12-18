"""RSS/Atom subscription storage, safe fetching, parsing, and scheduling."""

from __future__ import annotations

import hashlib
import calendar
import html
import ipaddress
import socket
import threading
from copy import deepcopy
from pathlib import Path
from functools import wraps, lru_cache
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from config import (
    RSS_AUTO_PAUSE_FAILURES,
    RSS_CACHE_FILE,
    RSS_DEFAULT_REFRESH_MINUTES,
    RSS_FEEDS_FILE,
    RSS_MAX_ITEMS,
    RSS_MAX_RESPONSE_SIZE,
    RSS_REQUEST_TIMEOUT_SECONDS,
)
from services.storage import path_lock, read_json_file, write_json_file


USER_AGENT = "Omnook-RSS/1.0 (+local personal reader)"
CONTENT_HTML_LIMIT = 40_000
OPML_MAX_FEEDS = 300
DEFAULT_CATEGORY = "未分类"
RSS_TIMEZONE = timezone(timedelta(hours=8))
RETRY_DELAYS_MINUTES = (5, 15, 30, 60, 180, 360)
_refresh_lock = threading.RLock()
_state_lock = threading.RLock()
_feed_locks: dict[str, threading.Lock] = {}
_active_feeds: set[str] = set()
_refresh_job: dict = {}
_refresh_jobs: dict[str, dict] = {}


def _transaction(function):
    """Serialize complete read-modify-write operations, not individual I/O calls."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        with _state_lock:
            return function(*args, **kwargs)
    return wrapped
_scheduler_stop = threading.Event()
_scheduler_thread: threading.Thread | None = None
_runtime_status = {
    "running": False,
    "refreshing": False,
    "activeFeedId": None,
    "lastRunAt": None,
}

_HTML_ALLOWED_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre", "code", "strong", "b", "em", "i", "u", "s",
    "del", "ins", "sub", "sup", "ul", "ol", "li", "dl", "dt", "dd",
    "a", "img", "figure", "figcaption", "table", "thead", "tbody",
    "tfoot", "tr", "th", "td", "div", "span", "section", "article",
    "header", "footer", "small", "mark", "abbr", "cite", "q", "time",
}
_HTML_VOID_TAGS = {"br", "hr", "img"}
_HTML_SKIP_TAGS = {"script", "style", "noscript", "iframe", "object", "embed", "form", "input", "button", "textarea", "select"}
_HTML_ALLOWED_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "width", "height"},
    "th": {"colspan", "rowspan"},
    "td": {"colspan", "rowspan"},
    "time": {"datetime"},
    "abbr": {"title"},
    "q": {"cite"},
    "blockquote": {"cite"},
}


class RssError(ValueError):
    pass


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


class _FeedDiscoveryParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._inside_title = False
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "title":
            self._inside_title = True
        if tag.lower() != "link":
            return
        rel = values.get("rel", "").lower()
        mime = values.get("type", "").lower()
        href = values.get("href", "")
        if "alternate" in rel and href and mime in {
            "application/rss+xml",
            "application/atom+xml",
        }:
            self.links.append((href, mime))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._inside_title = False

    def handle_data(self, data: str) -> None:
        if self._inside_title:
            self.title += data


class _HtmlSanitizer(HTMLParser):
    """Keep a readable subset of article markup and drop executable HTML."""

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.parts: list[str] = []
        self._skip_depth = 0
        self._stack: list[str] = []

    def _safe_url(self, value: str, attr: str) -> str | None:
        raw = html.unescape((value or "").strip())
        if not raw or raw.startswith("#"):
            return raw or None
        lowered = raw.lower()
        if lowered.startswith(("javascript:", "data:", "vbscript:", "file:", "about:")):
            return None
        if attr == "href" and lowered.startswith("mailto:"):
            address = raw.split(":", 1)[1]
            return f"mailto:{address}" if address and "@" in address else None
        if self.base_url and not urlparse(raw).scheme:
            raw = urljoin(self.base_url, raw)
        parsed = urlparse(raw)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            return None
        return raw

    def _format_attrs(self, tag: str, attrs: list[tuple[str, str | None]]) -> str:
        allowed = _HTML_ALLOWED_ATTRS.get(tag, set())
        pieces: list[str] = []
        href = None
        for key, value in attrs:
            name = (key or "").lower()
            if name not in allowed or value is None:
                continue
            if name in {"href", "src"}:
                safe = self._safe_url(value, name)
                if not safe:
                    continue
                if name == "href":
                    href = safe
                pieces.append(f'{name}="{html.escape(safe, quote=True)}"')
                continue
            if name in {"width", "height", "colspan", "rowspan"}:
                digits = "".join(ch for ch in value if ch.isdigit())
                if not digits:
                    continue
                pieces.append(f'{name}="{digits}"')
                continue
            pieces.append(f'{name}="{html.escape(value, quote=True)}"')
        if tag == "a" and href:
            pieces.append('target="_blank"')
            pieces.append('rel="noopener noreferrer"')
        return "".join(f" {item}" for item in pieces)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _HTML_SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth or tag not in _HTML_ALLOWED_TAGS:
            return
        attrs_html = self._format_attrs(tag, attrs)
        if tag == "a" and "href=" not in attrs_html:
            return
        if tag == "img" and "src=" not in attrs_html:
            return
        rendered = f"<{tag}{attrs_html}>"
        if tag in _HTML_VOID_TAGS:
            self.parts.append(rendered)
            return
        self._stack.append(tag)
        self.parts.append(rendered)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _HTML_SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth or tag in _HTML_VOID_TAGS or tag not in self._stack:
            return
        while self._stack:
            opened = self._stack.pop()
            self.parts.append(f"</{opened}>")
            if opened == tag:
                break

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self._skip_depth or tag in _HTML_SKIP_TAGS or tag not in _HTML_ALLOWED_TAGS:
            return
        attrs_html = self._format_attrs(tag, attrs)
        if tag == "a" and "href=" not in attrs_html:
            return
        if tag == "img" and "src=" not in attrs_html:
            return
        self.parts.append(f"<{tag}{attrs_html}>")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data:
            self.parts.append(html.escape(data))

    def result(self) -> str:
        while self._stack:
            self.parts.append(f"</{self._stack.pop()}>")
        return "".join(self.parts).strip()


@lru_cache(maxsize=512)
def sanitize_html(value: str | None, base_url: str = "") -> str:
    if not value:
        return ""
    parser = _HtmlSanitizer(base_url)
    try:
        parser.feed(value)
        parser.close()
        cleaned = parser.result()[:CONTENT_HTML_LIMIT]
        if cleaned and "<" not in cleaned:
            return f"<p>{cleaned}</p>"
        return cleaned
    except Exception:
        text = html.escape(_clean_text(value, CONTENT_HTML_LIMIT))
        return f"<p>{text}</p>" if text else ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stable_id(*parts: str) -> str:
    value = "\n".join(part or "" for part in parts)
    return hashlib.sha256(value.encode("utf-8", errors="ignore")).hexdigest()[:24]


def _feed_id(url: str) -> str:
    return f"feed_{_stable_id(url)[:16]}"


def _item_id(feed_id: str, guid: str, link: str, title: str, published: str | None) -> str:
    identity = guid or link or f"{title}\n{published or ''}"
    return f"item_{_stable_id(feed_id, identity)}"


def _saved_article_path(value: object) -> str | None:
    text = str(value or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or ".." in Path(text).parts:
        return None
    if Path(text).suffix.lower() not in {".md", ".txt"}:
        return None
    return text


def _clean_text(value: str | None, limit: int = 4000) -> str:
    if not value:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
        text = " ".join(parser.parts)
    except Exception:
        text = value
    return html.unescape(" ".join(text.split()))[:limit]


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child(element: ElementTree.Element, *names: str) -> ElementTree.Element | None:
    accepted = {name.lower() for name in names}
    return next((node for node in list(element) if _local_name(node.tag) in accepted), None)


def _child_text(element: ElementTree.Element, *names: str) -> str:
    node = _child(element, *names)
    return "" if node is None else "".join(node.itertext()).strip()


def _inner_xml(element: ElementTree.Element) -> str:
    parts: list[str] = []
    if element.text:
        parts.append(element.text)
    for child in list(element):
        parts.append(ElementTree.tostring(child, encoding="unicode"))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts).strip()


def _node_html(node: ElementTree.Element | None) -> str:
    if node is None:
        return ""
    content_type = (node.attrib.get("type") or "").lower()
    if content_type in {"text", "text/plain"}:
        text = "".join(node.itertext()).strip()
        return f"<p>{html.escape(text)}</p>" if text else ""
    if content_type in {"xhtml", "application/xhtml+xml"} or list(node):
        return _inner_xml(node)
    return (node.text or "").strip()


def _entry_html(entry: ElementTree.Element) -> str:
    for names in (("encoded",), ("content",), ("description",), ("summary",)):
        node = _child(entry, *names)
        if node is not None:
            markup = _node_html(node)
            if markup:
                return markup
    return ""


def _parse_timestamp(value: str | None) -> datetime | None:
    text = value.strip() if isinstance(value, str) else ""
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(text)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    try:
        return parsed.astimezone(timezone.utc)
    except OverflowError:
        return None


def _parse_datetime(value: str | None) -> str | None:
    timestamp = _parse_timestamp(value)
    if timestamp is not None:
        return timestamp.isoformat()
    return (value.strip()[:120] or None) if isinstance(value, str) else None


def _item_timestamp(item: dict) -> datetime | None:
    return _parse_timestamp(item.get("published")) or _parse_timestamp(item.get("fetchedAt"))


def _item_date(timestamp: datetime | None) -> date | None:
    if timestamp is None:
        return None
    try:
        return timestamp.astimezone(RSS_TIMEZONE).date()
    except OverflowError:
        return None


def validate_public_url(value: str) -> str:
    url = (value or "").strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise RssError("仅支持有效的 HTTP/HTTPS 地址")
    if parsed.username or parsed.password:
        raise RssError("订阅地址不能包含用户名或密码")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise RssError("无法解析订阅地址的域名") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%", 1)[0])
        if not ip.is_global:
            raise RssError("订阅地址不能指向本机、局域网或保留网络")
    return url


class _SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch(url: str, etag: str | None = None, last_modified: str | None = None) -> dict:
    url = validate_public_url(url)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.2",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    request = Request(url, headers=headers)
    opener = build_opener(_SafeRedirectHandler())
    try:
        with opener.open(request, timeout=RSS_REQUEST_TIMEOUT_SECONDS) as response:
            body = response.read(RSS_MAX_RESPONSE_SIZE + 1)
            if len(body) > RSS_MAX_RESPONSE_SIZE:
                raise RssError("订阅源响应体过大")
            return {
                "notModified": False,
                "url": response.geturl(),
                "contentType": response.headers.get_content_type(),
                "charset": response.headers.get_content_charset() or "utf-8",
                "etag": response.headers.get("ETag"),
                "lastModified": response.headers.get("Last-Modified"),
                "body": body,
            }
    except HTTPError as exc:
        if exc.code == 304:
            return {"notModified": True, "url": url, "body": b""}
        raise RssError(f"订阅源请求失败（HTTP {exc.code}）") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RssError(f"订阅源请求失败：{getattr(exc, 'reason', exc)}") from exc


def _normalize_feed(raw: dict) -> dict:
    url = str(raw.get("url") or "").strip()
    return {
        "id": str(raw.get("id") or _feed_id(url)),
        "name": str(raw.get("name") or url or "未命名订阅").strip(),
        "url": url,
        "siteUrl": raw.get("siteUrl"),
        "category": str(raw.get("category") or DEFAULT_CATEGORY).strip() or DEFAULT_CATEGORY,
        "enabled": raw.get("enabled") is not False,
        "refreshIntervalMinutes": max(15, int(raw.get("refreshIntervalMinutes") or RSS_DEFAULT_REFRESH_MINUTES)),
        "addedAt": raw.get("addedAt") or _now(),
        "lastCheckedAt": raw.get("lastCheckedAt"),
        "lastSuccessAt": raw.get("lastSuccessAt"),
        "lastError": raw.get("lastError"),
        "failureCount": max(0, int(raw.get("failureCount") or 0)),
        "autoPaused": bool(raw.get("autoPaused")),
        "etag": raw.get("etag"),
        "lastModified": raw.get("lastModified"),
    }


def _require_category_name(value: str) -> str:
    name = " ".join(str(value or "").split())
    if not name:
        raise RssError("分类名称不能为空")
    if len(name) > 40:
        raise RssError("分类名称不能超过 40 个字符")
    return name


def _merge_category_names(saved: list | None, feeds: list[dict]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()

    def add(name: str) -> None:
        cleaned = " ".join(str(name or "").split()) or DEFAULT_CATEGORY
        if cleaned not in seen:
            seen.add(cleaned)
            names.append(cleaned)

    add(DEFAULT_CATEGORY)
    if isinstance(saved, list):
        for item in saved:
            if isinstance(item, str) and item.strip():
                add(item)
    for feed in feeds:
        add(feed.get("category") or DEFAULT_CATEGORY)
    return names


def _read_state() -> tuple[list[dict], list[str]]:
    with path_lock(RSS_FEEDS_FILE):
        state = read_json_file(RSS_FEEDS_FILE, {"feeds": [], "categories": []})
    rows = state.get("feeds", []) if isinstance(state, dict) else []
    feeds = [_normalize_feed(row) for row in rows if isinstance(row, dict) and row.get("url")]
    saved = state.get("categories", []) if isinstance(state, dict) else []
    return feeds, _merge_category_names(saved, feeds)


def _write_state(feeds: list[dict], categories: list[str]) -> None:
    with path_lock(RSS_FEEDS_FILE):
        write_json_file(
            RSS_FEEDS_FILE,
            {
                "version": 2,
                "updatedAt": _now(),
                "categories": _merge_category_names(categories, feeds),
                "feeds": feeds,
            },
        )


def _read_feeds() -> list[dict]:
    feeds, _ = _read_state()
    return feeds


def _write_feeds(feeds: list[dict]) -> None:
    _, categories = _read_state()
    _write_state(feeds, categories)


def retry_delay_minutes(feed: dict) -> int:
    failures = max(0, int(feed.get("failureCount") or 0))
    if failures <= 0:
        return int(feed["refreshIntervalMinutes"])
    return RETRY_DELAYS_MINUTES[min(failures - 1, len(RETRY_DELAYS_MINUTES) - 1)]


def _checked_at(feed: dict) -> datetime | None:
    last = _parse_datetime(feed.get("lastCheckedAt"))
    if not last:
        return None
    try:
        return datetime.fromisoformat(last.replace("Z", "+00:00"))
    except ValueError:
        return None


def next_retry_at(feed: dict) -> str | None:
    if not feed.get("enabled"):
        return None
    checked = _checked_at(feed)
    if checked is None:
        return _now()
    return (checked + timedelta(minutes=retry_delay_minutes(feed))).astimezone(timezone.utc).isoformat()


def _normalize_item(raw: dict, feeds_by_name: dict[str, dict]) -> dict:
    feed = feeds_by_name.get(str(raw.get("feedName") or ""), {})
    feed_id = str(raw.get("feedId") or feed.get("id") or _feed_id(str(raw.get("feedUrl") or "")))
    title = _clean_text(str(raw.get("title") or "无标题"), 500)
    link = str(raw.get("link") or "").strip()
    published = _parse_datetime(raw.get("published"))
    guid = str(raw.get("guid") or "")
    feed_url = str(raw.get("feedUrl") or feed.get("url") or "")
    content_html = str(raw.get("contentHtml") or "")
    if content_html:
        content_html = sanitize_html(content_html, feed_url)
    summary = _clean_text(str(raw.get("summary") or content_html or ""))
    if not content_html and summary:
        content_html = f"<p>{html.escape(summary)}</p>"
    return {
        "id": str(raw.get("id") or _item_id(feed_id, guid, link, title, published)),
        "guid": guid or None,
        "title": title,
        "link": link,
        "summary": summary,
        "contentHtml": content_html,
        "author": _clean_text(str(raw.get("author") or ""), 300),
        "published": published,
        "fetchedAt": raw.get("fetchedAt") or None,
        "feedId": feed_id,
        "feedName": str(raw.get("feedName") or feed.get("name") or "未知来源"),
        "feedUrl": feed_url,
        "isRead": bool(raw.get("isRead", False)),
        "lastReadAt": raw.get("lastReadAt") or None,
        "isFavorite": bool(raw.get("isFavorite", False)),
        "readLater": bool(raw.get("readLater", False)),
        "archived": bool(raw.get("archived", False)),
        "articlePath": _saved_article_path(raw.get("articlePath")),
    }


def _cache_revision():
    try:
        stamp = RSS_CACHE_FILE.stat()
        return stamp.st_mtime_ns, stamp.st_size
    except FileNotFoundError:
        return 0, 0


@_transaction
def reading_changes(revision: str, item_id: str | None = None) -> dict:
    # A no-change poll does not parse the cache or transfer article bodies.
    current = "-".join(map(str, _cache_revision()))
    result = {"revision": current}
    if current != revision and item_id:
        try:
            item = get_item(item_id)
        except KeyError:
            result["selected"] = None
        else:
            result["selected"] = {key: item.get(key) for key in (
                "id", "isRead", "isFavorite", "readLater", "archived", "lastReadAt", "articlePath"
            )}
    return result


def _read_cache(feeds: list[dict] | None = None) -> dict:
    feeds = feeds if feeds is not None else _read_feeds()
    feed_info = tuple((feed["id"], feed["name"], feed["url"]) for feed in feeds)
    with path_lock(RSS_CACHE_FILE):
        revision = _cache_revision()
        return deepcopy(_cache_snapshot(str(RSS_CACHE_FILE), revision, feed_info))


@lru_cache(maxsize=1)
def _cache_snapshot(filename: str, revision: tuple, feed_info: tuple) -> dict:
    """Normalize once per file revision; callers receive independent mutable copies."""
    feeds_by_name = {name: {"id": identifier, "name": name, "url": url} for identifier, name, url in feed_info}
    state = read_json_file(Path(filename), {"items": [], "updatedAt": None})
    rows = state.get("items", []) if isinstance(state, dict) else []
    return {
        "version": 2,
        "revision": "-".join(map(str, revision)),
        "updatedAt": state.get("updatedAt") if isinstance(state, dict) else None,
        "items": [_normalize_item(row, feeds_by_name) for row in rows if isinstance(row, dict)],
    }


def _write_cache(items: list[dict]) -> None:
    ordinary = 0
    retained = []
    for item in items:
        protected = item.get("isFavorite") or item.get("readLater") or item.get("lastReadAt")
        if protected or ordinary < RSS_MAX_ITEMS:
            retained.append(item)
            if not protected:
                ordinary += 1
    with path_lock(RSS_CACHE_FILE):
        write_json_file(
            RSS_CACHE_FILE,
            {"version": 2, "updatedAt": _now(), "items": retained},
        )
        _cache_snapshot.cache_clear()


def _parse_feed(payload: bytes, feed: dict) -> tuple[dict, list[dict]]:
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as exc:
        raise RssError("订阅源不是有效的 RSS/Atom XML") from exc
    root_name = _local_name(root.tag)
    fetched_at = _now()
    entries: Iterable[ElementTree.Element]
    metadata: dict
    if root_name in {"rss", "rdf"}:
        channel = _child(root, "channel")
        if channel is None:
            channel = root
        entries = [node for node in channel.iter() if _local_name(node.tag) == "item"]
        metadata = {
            "title": _clean_text(_child_text(channel, "title"), 300),
            "siteUrl": _child_text(channel, "link") or None,
        }
    elif root_name == "feed":
        entries = [node for node in list(root) if _local_name(node.tag) == "entry"]
        site_url = None
        for node in list(root):
            if _local_name(node.tag) == "link" and node.attrib.get("rel", "alternate") == "alternate":
                site_url = node.attrib.get("href")
                if site_url:
                    break
        metadata = {"title": _clean_text(_child_text(root, "title"), 300), "siteUrl": site_url}
    else:
        raise RssError("暂不支持该订阅格式")

    items: list[dict] = []
    for entry in entries:
        title = _clean_text(_child_text(entry, "title"), 500) or "无标题"
        if root_name == "feed":
            link = ""
            for node in list(entry):
                if _local_name(node.tag) == "link" and node.attrib.get("rel", "alternate") == "alternate":
                    link = node.attrib.get("href", "")
                    if link:
                        break
            author_node = _child(entry, "author")
            author = _child_text(author_node, "name") if author_node is not None else ""
        else:
            link = _child_text(entry, "link")
            author = _child_text(entry, "author", "creator")
        link = urljoin(feed["url"], link.strip()) if link else ""
        guid = _child_text(entry, "guid", "id")
        published = _parse_datetime(_child_text(entry, "published", "updated", "pubdate", "date"))
        raw_html = _entry_html(entry)
        content_html = sanitize_html(raw_html, feed.get("siteUrl") or feed.get("url") or "")
        summary_source = _child_text(entry, "summary", "description", "content", "encoded")
        items.append({
            "id": _item_id(feed["id"], guid, link, title, published),
            "guid": guid or None,
            "title": title,
            "link": link,
            "summary": _clean_text(summary_source or content_html),
            "contentHtml": content_html,
            "author": _clean_text(author, 300),
            "published": published,
            "fetchedAt": fetched_at,
            "feedId": feed["id"],
            "feedName": feed["name"],
            "feedUrl": feed["url"],
            "isRead": False,
            "isFavorite": False,
            "readLater": False,
            "archived": False,
        })
    return metadata, items


def list_feeds() -> list[dict]:
    feeds = _read_feeds()
    cache = _read_cache(feeds)
    unread: dict[str, int] = {}
    total: dict[str, int] = {}
    for item in cache["items"]:
        total[item["feedId"]] = total.get(item["feedId"], 0) + 1
        if not item["isRead"] and not item["archived"]:
            unread[item["feedId"]] = unread.get(item["feedId"], 0) + 1
    return [
        {
            **feed,
            "unreadCount": unread.get(feed["id"], 0),
            "itemCount": total.get(feed["id"], 0),
            "retryDelayMinutes": retry_delay_minutes(feed),
            "nextRetryAt": next_retry_at(feed),
        }
        for feed in feeds
    ]


@_transaction
def add_feed(payload: dict) -> dict:
    url = validate_public_url(payload.get("url", ""))
    feeds, categories = _read_state()
    if any(feed["url"].rstrip("/") == url.rstrip("/") for feed in feeds):
        raise RssError("该订阅源已存在")
    category = _require_category_name(payload.get("category") or DEFAULT_CATEGORY)
    feed = _normalize_feed({
        **payload,
        "id": _feed_id(url),
        "url": url,
        "category": category,
        "name": str(payload.get("name") or urlparse(url).hostname or "未命名订阅"),
        "addedAt": _now(),
        "autoPaused": False,
        "failureCount": 0,
        "lastError": None,
    })
    feeds.append(feed)
    _write_state(feeds, categories)
    return feed


@_transaction
def update_feed(feed_id: str, changes: dict) -> dict:
    feeds, categories = _read_state()
    index = next((i for i, feed in enumerate(feeds) if feed["id"] == feed_id), None)
    if index is None:
        raise KeyError("订阅源不存在")
    if changes.get("url"):
        changes["url"] = validate_public_url(changes["url"])
        if any(feed["id"] != feed_id and feed["url"].rstrip("/") == changes["url"].rstrip("/") for feed in feeds):
            raise RssError("该订阅源已存在")
    if changes.get("category") is not None:
        changes["category"] = _require_category_name(changes["category"])
    next_feed = _normalize_feed({**feeds[index], **{key: value for key, value in changes.items() if value is not None}})
    if next_feed["url"] != feeds[index]["url"]:
        for key in ("etag", "lastModified", "lastCheckedAt", "lastSuccessAt", "lastError", "siteUrl"):
            next_feed[key] = None
        next_feed["failureCount"] = 0
        if next_feed["autoPaused"]:
            next_feed["enabled"] = True
        next_feed["autoPaused"] = False
    if changes.get("enabled") is True:
        next_feed["autoPaused"] = False
    elif changes.get("enabled") is False:
        next_feed["autoPaused"] = False
    feeds[index] = next_feed
    _write_state(feeds, categories)
    return next_feed


@_transaction
def delete_feed(feed_id: str, keep_favorites: bool = True) -> dict:
    feeds = _read_feeds()
    if not any(feed["id"] == feed_id for feed in feeds):
        raise KeyError("订阅源不存在")
    _write_feeds([feed for feed in feeds if feed["id"] != feed_id])
    cache = _read_cache(feeds)
    kept = [
        item for item in cache["items"]
        if item["feedId"] != feed_id or (keep_favorites and item["isFavorite"])
    ]
    removed = len(cache["items"]) - len(kept)
    _write_cache(kept)
    return {"removedItems": removed}


def discover(url: str) -> dict:
    response = _fetch(url)
    content_type = response.get("contentType", "")
    body = response["body"]
    if "xml" in content_type or body.lstrip().startswith(b"<?xml") or body.lstrip().startswith((b"<rss", b"<feed")):
        temporary = _normalize_feed({"url": response["url"], "name": urlparse(response["url"]).hostname or "订阅源"})
        metadata, items = _parse_feed(body, temporary)
        return {"siteTitle": metadata.get("title"), "feeds": [{"url": response["url"], "type": content_type, "title": metadata.get("title"), "preview": items[:3]}]}
    parser = _FeedDiscoveryParser()
    try:
        parser.feed(body.decode(response.get("charset") or "utf-8", errors="replace"))
    except Exception as exc:
        raise RssError("无法解析网站页面") from exc
    feeds = []
    for href, mime in parser.links:
        candidate = urljoin(response["url"], href)
        try:
            validate_public_url(candidate)
        except RssError:
            continue
        if not any(row["url"] == candidate for row in feeds):
            feeds.append({"url": candidate, "type": mime, "title": parser.title.strip() or None})
    if not feeds:
        raise RssError("该页面没有发现 RSS/Atom 订阅地址")
    return {"siteTitle": parser.title.strip() or None, "feeds": feeds}


def _outline_attr(node: ElementTree.Element, *names: str) -> str:
    attrib = {key.lower(): value for key, value in node.attrib.items()}
    for name in names:
        value = (attrib.get(name.lower()) or "").strip()
        if value:
            return value
    return ""


def _collect_opml_outlines(node: ElementTree.Element, category: str = "未分类") -> list[dict]:
    rows: list[dict] = []
    for child in list(node):
        if _local_name(child.tag) != "outline":
            rows.extend(_collect_opml_outlines(child, category))
            continue
        xml_url = _outline_attr(child, "xmlUrl", "xmlurl")
        title = _outline_attr(child, "title", "text") or urlparse(xml_url).hostname or "未命名订阅"
        html_url = _outline_attr(child, "htmlUrl", "htmlurl")
        child_category = _outline_attr(child, "category") or category
        if xml_url:
            rows.append({
                "name": title,
                "url": xml_url,
                "siteUrl": html_url or None,
                "category": child_category or "未分类",
            })
        nested_category = child_category if xml_url else (title or child_category or "未分类")
        rows.extend(_collect_opml_outlines(child, nested_category))
    return rows


def export_opml() -> str:
    feeds = _read_feeds()
    root = ElementTree.Element("opml", version="2.0")
    head = ElementTree.SubElement(root, "head")
    title = ElementTree.SubElement(head, "title")
    title.text = "Omnook RSS"
    date_created = ElementTree.SubElement(head, "dateCreated")
    date_created.text = _now()
    body = ElementTree.SubElement(root, "body")
    grouped: dict[str, list[dict]] = {}
    for feed in feeds:
        grouped.setdefault(feed["category"] or "未分类", []).append(feed)
    for category, group in grouped.items():
        folder = ElementTree.SubElement(body, "outline", text=category, title=category)
        for feed in group:
            attrs = {
                "type": "rss",
                "text": feed["name"],
                "title": feed["name"],
                "xmlUrl": feed["url"],
            }
            if feed.get("siteUrl"):
                attrs["htmlUrl"] = str(feed["siteUrl"])
            ElementTree.SubElement(folder, "outline", **attrs)
    ElementTree.indent(root, space="  ")
    return ElementTree.tostring(root, encoding="unicode", xml_declaration=True)


@_transaction
def import_opml(xml: str) -> dict:
    payload = (xml or "").lstrip("\ufeff").strip()
    if not payload:
        raise RssError("OPML 内容为空")
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as exc:
        raise RssError("不是有效的 OPML 文件") from exc
    if _local_name(root.tag) != "opml":
        raise RssError("不是有效的 OPML 文件")
    outlines = _collect_opml_outlines(root)
    if not outlines:
        raise RssError("OPML 中没有订阅源")
    if len(outlines) > OPML_MAX_FEEDS:
        raise RssError(f"一次最多导入 {OPML_MAX_FEEDS} 个订阅源")

    feeds = _read_feeds()
    existing = {feed["url"].rstrip("/") for feed in feeds}
    imported: list[dict] = []
    skipped: list[dict] = []
    failed: list[dict] = []
    seen: set[str] = set()
    for row in outlines:
        try:
            url = validate_public_url(row["url"])
        except RssError as exc:
            failed.append({"url": row["url"], "name": row["name"], "error": str(exc)})
            continue
        key = url.rstrip("/")
        if key in existing or key in seen:
            skipped.append({"url": url, "name": row["name"]})
            continue
        feed = _normalize_feed({
            "id": _feed_id(url),
            "url": url,
            "name": row["name"] or urlparse(url).hostname or "未命名订阅",
            "siteUrl": row.get("siteUrl"),
            "category": row.get("category") or "未分类",
            "addedAt": _now(),
        })
        feeds.append(feed)
        seen.add(key)
        imported.append({"id": feed["id"], "name": feed["name"], "url": feed["url"], "category": feed["category"]})
    if imported:
        _write_feeds(feeds)
    return {
        "imported": len(imported),
        "skipped": len(skipped),
        "failed": len(failed),
        "feeds": imported,
        "skippedFeeds": skipped[:50],
        "failedFeeds": failed[:50],
    }


def refresh_feed(feed_id: str, force: bool = False) -> dict:
    with _refresh_lock:
        lock = _feed_locks.setdefault(feed_id, threading.Lock())
    if not lock.acquire(blocking=False):
        return {"success": True, "feedId": feed_id, "skipped": True, "newItems": 0}
    try:
        return _refresh_feed(feed_id, force)
    finally:
        lock.release()


def _refresh_feed(feed_id: str, force: bool) -> dict:
    with _state_lock:
        feeds = _read_feeds()
        index = next((i for i, feed in enumerate(feeds) if feed["id"] == feed_id), None)
        if index is None:
            raise KeyError("订阅源不存在")
        feed = feeds[index]
        if not feed["enabled"] and not force:
            return {"success": False, "feedId": feed_id, "error": "订阅源已停用", "newItems": 0}
    with _refresh_lock:
        _active_feeds.add(feed_id)
        _runtime_status.update({"refreshing": True, "activeFeedId": feed_id})
    try:
        response = None
        failure = None
        try:
            response = _fetch(feed["url"], feed.get("etag"), feed.get("lastModified"))
            parsed = None if response.get("notModified") else _parse_feed(response["body"], feed)
        except Exception as exc:
            failure = exc
        with _state_lock:
            feeds = _read_feeds()
            index = next((i for i, row in enumerate(feeds) if row["id"] == feed_id), None)
            if index is None or feeds[index]["url"] != feed["url"] or feeds[index]["addedAt"] != feed["addedAt"]:
                return {"success": False, "feedId": feed_id, "error": "订阅已删除或地址已变更，本次结果已丢弃", "newItems": 0}
            feed = feeds[index]
            feed["lastCheckedAt"] = _now()
            if failure is not None:
                feed["failureCount"] = int(feed.get("failureCount") or 0) + 1
                if feed["failureCount"] >= RSS_AUTO_PAUSE_FAILURES:
                    feed["enabled"] = False
                    feed["autoPaused"] = True
                    feed["lastError"] = f"{failure}（连续失败 {feed['failureCount']} 次，已自动停用）"
                else:
                    feed["lastError"] = f"{failure}（将在 {retry_delay_minutes(feed)} 分钟后重试）"
                _write_feeds(feeds)
                return {"success": False, "feedId": feed_id, "error": feed["lastError"], "newItems": 0,
                        "autoPaused": feed["autoPaused"], "failureCount": feed["failureCount"], "retryDelayMinutes": retry_delay_minutes(feed)}
            new_count = 0
            if not response.get("notModified"):
                metadata, fetched_items = parsed
                cache = _read_cache(feeds)
                existing = {item["id"]: item for item in cache["items"]}
                for item in fetched_items:
                    item["feedName"] = feed["name"]
                    old = existing.get(item["id"])
                    if old:
                        carried = {key: old[key] for key in ("isRead", "isFavorite", "readLater", "archived", "lastReadAt")}
                        if old.get("articlePath"):
                            carried["articlePath"] = old["articlePath"]
                        item.update(carried)
                    else:
                        new_count += 1
                    existing[item["id"]] = item
                items = list(existing.values())
                items.sort(key=lambda row: row.get("published") or row.get("fetchedAt") or "", reverse=True)
                _write_cache(items)
                feed["siteUrl"] = metadata.get("siteUrl") or feed.get("siteUrl")
                feed["etag"] = response.get("etag")
                feed["lastModified"] = response.get("lastModified")
            feed["lastSuccessAt"] = _now()
            feed["lastError"] = None
            feed["failureCount"] = 0
            if feed.get("autoPaused"):
                feed["enabled"] = True
                feed["autoPaused"] = False
            feeds[index] = feed
            _write_feeds(feeds)
            return {"success": True, "feedId": feed_id, "notModified": bool(response.get("notModified")), "newItems": new_count, "autoPaused": False}
    finally:
        with _refresh_lock:
            _active_feeds.discard(feed_id)
            _runtime_status.update({"refreshing": bool(_active_feeds), "activeFeedId": next(iter(_active_feeds), None), "lastRunAt": _now()})


def refresh_all(failed_only: bool = False) -> dict:
    feeds = _read_feeds()
    if failed_only:
        targets = [
            feed for feed in feeds
            if feed.get("autoPaused") or (feed["enabled"] and (feed.get("lastError") or feed.get("failureCount")))
        ]
    else:
        targets = [feed for feed in feeds if feed["enabled"]]
    def run(feed):
        try:
            return refresh_feed(feed["id"], force=failed_only)
        except KeyError:
            return {"success": False, "feedId": feed["id"], "error": "订阅已删除", "newItems": 0}
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="rss-fetch") as executor:
        results = list(executor.map(run, targets))
    return {
        "success": all(result["success"] for result in results) if results else True,
        "results": results,
        "newItems": sum(result.get("newItems", 0) for result in results),
    }


def list_items(
    feed_id: str | None = None,
    category: str | None = None,
    status: str = "all",
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 100,
    include_content: bool = True,
    *,
    date_filter: date | None = None,
    paper_topic: str | None = None,
) -> dict:
    from services import rss_papers

    feeds = _read_feeds()
    category_feed_ids = {feed["id"] for feed in feeds if not category or feed["category"] == category}
    cache = _read_cache(feeds)
    rss_papers.annotate(cache["items"])
    query = (keyword or "").strip().lower()
    rows = []
    for item in cache["items"]:
        if feed_id and item["feedId"] != feed_id:
            continue
        if category and item["feedId"] not in category_feed_ids:
            continue
        if status == "unread" and (item["isRead"] or item["archived"]):
            continue
        if status == "favorite" and not item["isFavorite"]:
            continue
        if status == "history" and not item["lastReadAt"]:
            continue
        if status == "later" and not item["readLater"]:
            continue
        if status == "archived" and not item["archived"]:
            continue
        if status == "all" and item["archived"]:
            continue
        paper = item.get("paperClassification")
        translated = f"{paper['titleZh']} {paper['takeaway']}" if paper else ""
        if query and query not in f"{item['title']} {item['summary']} {item['author']} {translated}".lower():
            continue
        timestamp = _parse_timestamp(item["lastReadAt"]) if status == "history" else _item_timestamp(item)
        if date_filter is not None and _item_date(timestamp) != date_filter:
            continue
        rows.append((timestamp, item))
    rows.sort(key=lambda row: (row[0] is not None, row[0]), reverse=True)
    paper_topics = {topic: 0 for topic in rss_papers.TOPICS}
    paper_topics["unclassified"] = 0
    for _, item in rows:
        if not rss_papers.supported(item.get("feedUrl")):
            continue
        paper = item.get("paperClassification")
        for topic in paper["topics"] if paper else ["unclassified"]:
            paper_topics[topic] += 1
    if paper_topic:
        rows = [(timestamp, item) for timestamp, item in rows
                if rss_papers.supported(item.get("feedUrl")) and (
                    not item.get("paperClassification") if paper_topic == "unclassified"
                    else paper_topic in (item.get("paperClassification") or {}).get("topics", []))]
    total = len(rows)
    start = (page - 1) * page_size
    all_items = cache["items"]
    counts = {
        "all": sum(not item["archived"] for item in all_items),
        "unread": sum(not item["isRead"] and not item["archived"] for item in all_items),
        "favorite": sum(item["isFavorite"] for item in all_items),
        "history": sum(bool(item["lastReadAt"]) for item in all_items),
        "later": sum(item["readLater"] for item in all_items),
        "archived": sum(item["archived"] for item in all_items),
    }
    selected = []
    for timestamp, row in rows[start:start + page_size]:
        day = _item_date(timestamp)
        entry = {**row, "date": day.isoformat() if day else None}
        if not include_content:
            entry.pop("contentHtml", None)
        selected.append(entry)
    return {"items": selected, "total": total, "page": page, "pageSize": page_size, "counts": counts,
            "updatedAt": cache["updatedAt"], "revision": cache["revision"], "paperTopics": paper_topics}


def get_item(item_id: str) -> dict:
    item = next((row for row in _read_cache()["items"] if row["id"] == item_id), None)
    if item is None:
        raise KeyError("条目不存在")
    return item


def start_refresh_job(failed_only: bool = False) -> dict:
    with _refresh_lock:
        if _refresh_job.get("state") == "running":
            return dict(_refresh_job)
        _refresh_job.clear()
        _refresh_job.update({"id": uuid4().hex, "state": "running", "startedAt": _now(), "result": None})
        job = dict(_refresh_job)
        _refresh_jobs[job["id"]] = job
        while len(_refresh_jobs) > 20:
            _refresh_jobs.pop(next(iter(_refresh_jobs)))
        def run():
            try:
                result = refresh_all(failed_only)
                with _refresh_lock:
                    _refresh_job.update({"state": "complete", "result": result})
                    job.update(_refresh_job)
            except Exception as exc:
                with _refresh_lock:
                    _refresh_job.update({"state": "failed", "error": str(exc)})
                    job.update(_refresh_job)
        threading.Thread(target=run, name="rss-refresh-job", daemon=True).start()
        return dict(_refresh_job)


def refresh_job(job_id: str | None = None) -> dict:
    with _refresh_lock:
        job = _refresh_jobs.get(job_id) if job_id else _refresh_job
        if job is None:
            raise KeyError("刷新任务不存在")
        return {**job, "activeFeedIds": list(_active_feeds) if job.get("state") == "running" else []}


@_transaction
def update_item(item_id: str, changes: dict) -> dict:
    cache = _read_cache()
    item = next((row for row in cache["items"] if row["id"] == item_id), None)
    if item is None:
        raise KeyError("条目不存在")
    if changes.get("opened"):
        item["lastReadAt"] = _now()
        item["isRead"] = True
    for key in ("isRead", "isFavorite", "readLater", "archived"):
        if changes.get(key) is not None:
            item[key] = bool(changes[key])
    _write_cache(cache["items"])
    return item


@_transaction
def clear_reading_history() -> int:
    cache = _read_cache()
    cleared = 0
    for item in cache["items"]:
        if item.get("lastReadAt"):
            item["lastReadAt"] = None
            cleared += 1
    if cleared:
        _write_cache(cache["items"])
    return cleared


@_transaction
def store_saved_article(item_id: str, markdown: str, cover: tuple[str, bytes] | None) -> dict:
    """Attach a library file to one item. A path that still exists is kept as-is."""
    from services import article

    cache = _read_cache()
    item = next((row for row in cache["items"] if row["id"] == item_id), None)
    if item is None:
        raise KeyError("条目不存在")
    existing = item.get("articlePath")
    if existing and article.library_text_exists(existing):
        return {"path": existing, "title": Path(existing).stem, "alreadySaved": True}
    saved = article.save_library_markdown(item.get("title") or "未命名文章", markdown, cover)
    item["articlePath"] = saved["path"]
    _write_cache(cache["items"])
    return {"path": saved["path"], "title": saved["title"], "alreadySaved": False, "cover": bool(saved["cover"])}


@_transaction
def mark_older_unread_read(feed_id: str, months: int = 3) -> dict:
    """Keep 1–6 calendar months unread, scoped to one existing feed."""
    if type(months) is not int or not 1 <= months <= 6:
        raise RssError("保留月数必须为 1 到 6 的整数")
    feeds = _read_feeds()
    if not any(feed["id"] == feed_id for feed in feeds):
        raise KeyError("订阅源不存在")
    current = datetime.now(RSS_TIMEZONE)
    month_index = current.year * 12 + current.month - 1 - months
    year, month = divmod(month_index, 12)
    month += 1
    cutoff = current.replace(year=year, month=month, day=min(current.day, calendar.monthrange(year, month)[1]))
    cache = _read_cache(feeds)
    updated = 0
    for item in cache["items"]:
        if item["feedId"] != feed_id or item["isRead"] or item["archived"]:
            continue
        timestamp = _item_timestamp(item)
        if timestamp is not None and timestamp < cutoff:
            item["isRead"] = True
            updated += 1
    if updated:
        _write_cache(cache["items"])
    return {"feedId": feed_id, "months": months, "updated": updated, "cutoff": cutoff.isoformat()}


@_transaction
def update_items(ids: list[str], changes: dict) -> int:
    wanted = set(ids)
    if not wanted:
        return 0
    cache = _read_cache()
    updated = 0
    for item in cache["items"]:
        if item["id"] not in wanted:
            continue
        for key in ("isRead", "isFavorite", "readLater", "archived"):
            if changes.get(key) is not None:
                item[key] = bool(changes[key])
        updated += 1
    _write_cache(cache["items"])
    return updated


def status() -> dict:
    feeds = list_feeds()
    return {
        **_runtime_status,
        "feedCount": len(feeds),
        "enabledFeedCount": sum(feed["enabled"] for feed in feeds),
        "errorFeedCount": sum(bool(feed["lastError"]) or feed.get("autoPaused") for feed in feeds),
        "autoPausedCount": sum(bool(feed.get("autoPaused")) for feed in feeds),
    }


def list_categories() -> list[dict]:
    feeds, categories = _read_state()
    counts: dict[str, int] = {}
    for feed in feeds:
        name = feed.get("category") or DEFAULT_CATEGORY
        counts[name] = counts.get(name, 0) + 1
    return [{"name": name, "feedCount": counts.get(name, 0)} for name in categories]


@_transaction
def add_category(name: str) -> dict:
    name = _require_category_name(name)
    feeds, categories = _read_state()
    if name in categories:
        raise RssError("分类已存在")
    categories.append(name)
    _write_state(feeds, categories)
    return {"name": name, "feedCount": 0}


@_transaction
def rename_category(old_name: str, new_name: str) -> dict:
    old_name = " ".join(str(old_name or "").split())
    new_name = _require_category_name(new_name)
    if old_name == DEFAULT_CATEGORY:
        raise RssError("不能重命名默认分类")
    feeds, categories = _read_state()
    if old_name not in categories:
        raise RssError("分类不存在")
    if new_name != old_name and new_name in categories:
        raise RssError("目标分类已存在，请使用合并")
    for feed in feeds:
        if feed["category"] == old_name:
            feed["category"] = new_name
    categories = [new_name if name == old_name else name for name in categories]
    _write_state(feeds, categories)
    return {"name": new_name, "feedCount": sum(feed["category"] == new_name for feed in feeds)}


@_transaction
def merge_categories(source: str, target: str) -> dict:
    source = " ".join(str(source or "").split())
    target = _require_category_name(target)
    if source == target:
        raise RssError("不能将分类合并到自身")
    feeds, categories = _read_state()
    if source not in categories:
        raise RssError("要合并的分类不存在")
    if target not in categories:
        categories.append(target)
    moved = 0
    for feed in feeds:
        if feed["category"] == source:
            feed["category"] = target
            moved += 1
    if source != DEFAULT_CATEGORY:
        categories = [name for name in categories if name != source]
    _write_state(feeds, categories)
    return {"source": source, "target": target, "moved": moved}


@_transaction
def delete_category(name: str, reassign_to: str = DEFAULT_CATEGORY) -> dict:
    name = " ".join(str(name or "").split())
    reassign_to = _require_category_name(reassign_to or DEFAULT_CATEGORY)
    if name == DEFAULT_CATEGORY:
        raise RssError("不能删除默认分类")
    if name == reassign_to:
        raise RssError("不能将分类重新分配到自身")
    feeds, categories = _read_state()
    if name not in categories:
        raise RssError("分类不存在")
    if reassign_to not in categories:
        categories.append(reassign_to)
    moved = 0
    for feed in feeds:
        if feed["category"] == name:
            feed["category"] = reassign_to
            moved += 1
    categories = [item for item in categories if item != name]
    _write_state(feeds, categories)
    return {"name": name, "reassignTo": reassign_to, "moved": moved}


def _is_due(feed: dict) -> bool:
    if not feed["enabled"]:
        return False
    checked = _checked_at(feed)
    if checked is None:
        return True
    return datetime.now(timezone.utc) - checked >= timedelta(minutes=retry_delay_minutes(feed))


def _scheduler_loop() -> None:
    _runtime_status["running"] = True
    while not _scheduler_stop.wait(60):
        for feed in _read_feeds():
            if _scheduler_stop.is_set():
                break
            if _is_due(feed):
                try:
                    refresh_feed(feed["id"])
                except KeyError:
                    pass  # Deleted since the scheduler snapshot was read.
    _runtime_status["running"] = False


def start_scheduler() -> None:
    global _scheduler_thread
    if _scheduler_thread and _scheduler_thread.is_alive():
        return
    _scheduler_stop.clear()
    _scheduler_thread = threading.Thread(target=_scheduler_loop, name="rss-refresh", daemon=True)
    _scheduler_thread.start()


def stop_scheduler() -> None:
    _scheduler_stop.set()
    if _scheduler_thread and _scheduler_thread.is_alive():
        _scheduler_thread.join(timeout=2)
