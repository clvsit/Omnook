from __future__ import annotations

import hashlib
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

NS = {
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
}

BLOCK_TAGS = {
    "p": "paragraph",
    "h1": "heading",
    "h2": "heading",
    "h3": "heading",
    "h4": "heading",
    "h5": "heading",
    "h6": "heading",
    "blockquote": "quote",
    "li": "list_item",
    "pre": "preformatted",
}
_WHITESPACE = re.compile(r"\s+")


class EpubParseError(ValueError):
    pass


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self._kind: str | None = None
        self._buf: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, _attrs) -> None:  # type: ignore[no-untyped-def]
        if tag in {"script", "style"}:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "br":
            self._buf.append("\n")
            return
        if tag in BLOCK_TAGS:
            self._flush()
            self._kind = BLOCK_TAGS[tag]

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
            return
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip or not data:
            return
        self._buf.append(data)

    def _flush(self) -> None:
        kind = self._kind or "paragraph"
        raw = "".join(self._buf)
        self._buf = []
        self._kind = None
        # Inline tags such as per-character spans must not gain a space.
        # Preformatted blocks keep their internal spacing.
        text = raw.strip() if kind == "preformatted" else _WHITESPACE.sub(" ", raw).strip()
        if text:
            self.blocks.append((kind, text))


@dataclass
class ParsedChapter:
    title: str
    href: str
    paragraphs: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ParsedBook:
    title: str
    author: str | None
    language: str | None
    description: str | None
    cover_bytes: bytes | None
    cover_suffix: str
    chapters: list[ParsedChapter]


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1]


def parse_epub(path: Path) -> ParsedBook:
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise EpubParseError("不是有效的 EPUB 文件") from exc
    with archive:
        entries = archive.infolist()
        if len(entries) > 10000 or sum(entry.file_size for entry in entries) > 300 * 1024 * 1024 or any(entry.file_size > 20 * 1024 * 1024 for entry in entries):
            raise EpubParseError("EPUB 解压后的内容超过大小限制")
        try:
            if archive.read("mimetype").strip() != b"application/epub+zip":
                raise EpubParseError("缺少 EPUB mimetype")
            container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
        except Exception as exc:
            raise EpubParseError("EPUB 容器无法解析") from exc
        rootfile = container.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
        if rootfile is None or not rootfile.get("full-path"):
            raise EpubParseError("找不到 OPF 清单")
        opf_path = rootfile.get("full-path", "")
        try:
            opf = ElementTree.fromstring(archive.read(opf_path))
        except (KeyError, ElementTree.ParseError, RuntimeError, zipfile.BadZipFile) as exc:
            raise EpubParseError("EPUB 书籍清单无法解析") from exc
        metadata = opf.find("{http://www.idpf.org/2007/opf}metadata")
        title = "未命名书籍"
        author = None
        language = None
        description = None
        if metadata is not None:
            title_el = metadata.find("{http://purl.org/dc/elements/1.1/}title")
            creator = metadata.find("{http://purl.org/dc/elements/1.1/}creator")
            lang = metadata.find("{http://purl.org/dc/elements/1.1/}language")
            desc = metadata.find("{http://purl.org/dc/elements/1.1/}description")
            if title_el is not None and title_el.text:
                title = title_el.text.strip()
            if creator is not None and creator.text:
                author = creator.text.strip()
            if lang is not None and lang.text:
                language = lang.text.strip()
            if desc is not None and desc.text:
                description = desc.text.strip()
        manifest = {
            item.get("id"): item
            for item in opf.findall("{http://www.idpf.org/2007/opf}manifest/{http://www.idpf.org/2007/opf}item")
            if item.get("id")
        }
        spine = [
            item.get("idref")
            for item in opf.findall("{http://www.idpf.org/2007/opf}spine/{http://www.idpf.org/2007/opf}itemref")
            if item.get("idref")
        ]
        opf_dir = posixpath.dirname(opf_path)
        chapters: list[ParsedChapter] = []
        for item_id in spine:
            item = manifest.get(item_id or "")
            if item is None:
                continue
            href = item.get("href") or ""
            media = item.get("media-type") or ""
            if "html" not in media and not href.lower().endswith((".xhtml", ".html", ".htm")):
                continue
            full = posixpath.normpath(posixpath.join(opf_dir, href))
            try:
                raw = archive.read(full)
            except KeyError:
                continue
            extractor = _TextExtractor()
            extractor.feed(raw.decode("utf-8", errors="ignore"))
            extractor.close()
            if not extractor.blocks:
                continue
            heading = next((text for kind, text in extractor.blocks if kind == "heading"), None)
            # A spine file with no heading is the next page of the current chapter.
            # Numbering it from the spine slot made the second page look like “第 3 章”.
            if heading or not chapters:
                chapters.append(
                    ParsedChapter(
                        title=(heading or "正文")[:500],
                        href=href,
                        paragraphs=extractor.blocks,
                    )
                )
            else:
                chapters[-1].paragraphs.extend(extractor.blocks)
        cover_bytes = None
        cover_suffix = ".jpg"
        cover_item = next(
            (
                item
                for item in manifest.values()
                if (item.get("properties") or "").find("cover-image") >= 0
                or (item.get("id") or "").lower() in {"cover", "cover-image"}
            ),
            None,
        )
        if cover_item is not None:
            href = cover_item.get("href") or ""
            full = posixpath.normpath(posixpath.join(opf_dir, href))
            try:
                cover_bytes = archive.read(full)
                suffix = Path(href).suffix.lower()
                if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                    cover_suffix = suffix if suffix != ".jpeg" else ".jpg"
            except KeyError:
                cover_bytes = None
        if not chapters:
            raise EpubParseError("没有解析到可阅读章节")
        return ParsedBook(
            title=title,
            author=author,
            language=language,
            description=description,
            cover_bytes=cover_bytes,
            cover_suffix=cover_suffix,
            chapters=chapters,
        )


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
