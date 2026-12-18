"""Save one RSS item into the article library as Markdown."""

from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser
from urllib.request import Request, build_opener

from services import article, rss


_COVER_LIMIT = 2_000_000


class _HtmlMarkdown(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.lists: list[str | int] = []
        self.links: list[tuple[int, str]] = []
        self.pre = 0
        self.skip = 0
        self.image: str | None = None

    def _append(self, text: str) -> None:
        self.out.append(text)

    def _break(self, count: int = 2) -> None:
        tail = "".join(self.out)
        if not tail or tail.endswith("> "):
            return
        existing = len(tail) - len(tail.rstrip("\n"))
        missing = count - existing
        if missing > 0:
            self._append("\n" * missing)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {(key or "").lower(): value or "" for key, value in attrs}
        if tag in {"script", "style", "noscript"}:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._break()
            self._append("#" * int(tag[1]) + " ")
        elif tag in {"p", "div", "section", "article", "header", "footer", "figure", "figcaption", "dt", "dd"}:
            self._break()
        elif tag == "br":
            self._append("\n")
        elif tag == "hr":
            self._break()
            self._append("---")
            self._break()
        elif tag == "blockquote":
            self._break()
            self._append("> ")
        elif tag == "pre":
            self._break()
            self._append("```\n")
            self.pre += 1
        elif tag == "code" and not self.pre:
            self._append("`")
        elif tag in {"strong", "b"}:
            self._append("**")
        elif tag in {"em", "i"}:
            self._append("*")
        elif tag in {"s", "del"}:
            self._append("~~")
        elif tag == "ul":
            self._break()
            self.lists.append("ul")
        elif tag == "ol":
            self._break()
            self.lists.append(0)
        elif tag == "li":
            self._break(1)
            indent = "  " * max(0, len(self.lists) - 1)
            if self.lists and isinstance(self.lists[-1], int):
                self.lists[-1] += 1
                marker = f"{self.lists[-1]}. "
            else:
                marker = "- "
            self._append(indent + marker)
        elif tag == "a":
            self.links.append((len(self.out), attr.get("href") or ""))
        elif tag == "img":
            src = attr.get("src") or ""
            alt = attr.get("alt") or ""
            if src and self.image is None:
                self.image = src
            if src:
                safe_alt = alt.replace("[", "").replace("]", "")
                self._append(f"![{safe_alt}]({src})")
        elif tag == "tr":
            self._break(1)
        elif tag in {"td", "th"}:
            self._append(" | ")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript"} and self.skip:
            self.skip -= 1
            return
        if self.skip:
            return
        if tag == "pre" and self.pre:
            self.pre -= 1
            self._append("\n```")
            self._break()
        elif tag == "code" and not self.pre:
            self._append("`")
        elif tag in {"strong", "b"}:
            self._append("**")
        elif tag in {"em", "i"}:
            self._append("*")
        elif tag in {"s", "del"}:
            self._append("~~")
        elif tag in {"ul", "ol"} and self.lists:
            self.lists.pop()
            self._break()
        elif tag == "a":
            self._close_link()

    def handle_data(self, data: str) -> None:
        if self.skip or not data:
            return
        if self.pre:
            self._append(data)
            return
        text = re.sub(r"[ \t\r\f\v]+", " ", data.replace("\n", " "))
        if not text.strip():
            tail = "".join(self.out)
            if tail and not tail.endswith((" ", "\n")):
                self._append(" ")
            return
        self._append(text.replace("[", "\\[").replace("]", "\\]"))

    def _close_link(self) -> None:
        if not self.links:
            return
        start, href = self.links.pop()
        label = re.sub(r"\s+", " ", "".join(self.out[start:])).strip() or href
        del self.out[start:]
        if href:
            self._append(f"[{label}]({href})")
        elif label:
            self._append(label)

    def result(self) -> tuple[str, str | None]:
        while self.links:
            self._close_link()
        text = "".join(self.out)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip(), self.image


def html_to_markdown(value: str) -> tuple[str, str | None]:
    parser = _HtmlMarkdown()
    try:
        parser.feed(value or "")
        parser.close()
    except Exception:
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()
        return plain, None
    return parser.result()


def _one_line(value: str) -> str:
    return " ".join(str(value or "").split())


def render_article(item: dict) -> tuple[str, str | None]:
    html = str(item.get("contentHtml") or "")
    if not html.strip() and item.get("summary"):
        html = f"<p>{escape(str(item['summary']))}</p>"
    body, image = html_to_markdown(html)
    lines = []
    feed = _one_line(item.get("feedName") or "")
    author = _one_line(item.get("author") or "")
    link = str(item.get("link") or "").strip()
    if feed:
        lines.append(f"> 来自「{feed}」")
    if author:
        lines.append(f"> {author}")
    if link.startswith(("http://", "https://")):
        lines.append(f"> [阅读原文]({link})")
    header = "\n".join(lines)
    text = f"{header}\n\n{body}".strip() if header or body else "这条订阅没有提供正文。"
    return f"{text}\n", image


def _image_suffix(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    return None


def download_cover(url: str) -> tuple[str, bytes] | None:
    try:
        safe = rss.validate_public_url(url)
        request = Request(safe, headers={"User-Agent": rss.USER_AGENT, "Accept": "image/*"})
        opener = build_opener(rss._SafeRedirectHandler())
        with opener.open(request, timeout=12) as response:
            data = response.read(_COVER_LIMIT + 1)
    except Exception:
        return None
    if not data or len(data) > _COVER_LIMIT:
        return None
    suffix = _image_suffix(data)
    if suffix is None:
        return None
    return suffix, data


def _drop_first_image(markdown: str, url: str) -> str:
    pattern = re.compile(r"!\[[^\]]*\]\(" + re.escape(url) + r"\)\n*")
    return pattern.sub("", markdown, count=1).strip() + "\n"


def save_item(item_id: str) -> dict:
    item = rss.get_item(item_id)
    existing = item.get("articlePath")
    if existing and article.library_text_exists(existing):
        from pathlib import Path
        return {"path": existing, "title": Path(existing).stem, "alreadySaved": True}
    text, image = render_article(item)
    cover = download_cover(image) if image else None
    if cover and image:
        text = _drop_first_image(text, image)
    return rss.store_saved_article(item_id, text, cover)
