import asyncio
import json
from urllib.parse import urlencode, quote

from fastapi import APIRouter, HTTPException, Query

from .web_content import download_public, public_url

router = APIRouter()


async def fetch_json(url):
    raw, _, _ = await asyncio.to_thread(download_public, url, 4 * 1024 * 1024)
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError):
        raise HTTPException(502, "在线来源返回了无法识别的数据") from None


@router.get("/search")
async def search(query: str = Query(min_length=1, max_length=200),
                 source: str = Query(default="wikisource", pattern="^(wikisource|gutenberg)$"),
                 page: int = Query(default=1, ge=1, le=100)):
    if source == "gutenberg":
        data = await fetch_json("https://gutendex.com/books/?" + urlencode({"search": query, "mime_type": "application/epub+zip", "page": page}))
        items = []
        for book in data.get("results", []):
            url = (book.get("formats") or {}).get("application/epub+zip")
            if url:
                try:
                    url = public_url(url)
                except HTTPException:
                    continue
                items.append({"id": str(book["id"]), "title": book.get("title", ""),
                              "author": "、".join(item.get("name", "") for item in book.get("authors", [])),
                              "url": url, "kind": "book"})
        return {"items": items, "has_next": bool(data.get("next"))}
    data = await fetch_json("https://zh.wikisource.org/w/api.php?" + urlencode({
        "action": "query", "list": "search", "srsearch": query, "srnamespace": 0,
        "srlimit": 20, "sroffset": (page - 1) * 20, "format": "json", "utf8": 1,
    }))
    if data.get("error"):
        raise HTTPException(502, "维基文库暂时无法完成搜索")
    return {"items": [{"id": str(item["pageid"]), "title": item["title"], "author": "维基文库",
                       "url": "https://zh.wikisource.org/wiki/" + quote(item["title"].replace(" ", "_"), safe="/"),
                       "kind": "article"} for item in data.get("query", {}).get("search", [])],
            "has_next": bool(data.get("continue"))}
