"""Disposable local acceptance app: real routes/storage, fixture external services only."""
import argparse
from contextlib import asynccontextmanager
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
parser = argparse.ArgumentParser()
parser.add_argument("--data-dir", required=True)
parser.add_argument("--port", type=int, default=18765)
args = parser.parse_args()
data_dir = Path(args.data_dir).resolve()
assert data_dir.is_relative_to(ROOT / "data" / "booklight-acceptance")
data_dir.mkdir(parents=True, exist_ok=True)
assert not (data_dir / "booklight.db").exists(), "Use a fresh acceptance directory"
os.environ["BOOKLIGHT_DATA_DIR"] = str(data_dir)
os.environ["BOOKLIGHT_DATABASE_URL"] = f"sqlite+aiosqlite:///{(data_dir / 'booklight.db').as_posix()}"

from fastapi import FastAPI, HTTPException
from booklight import ai, imports
from booklight.database import initialize_database, close_database, session_factory
from booklight.models import Shelf, ShelfBook
from booklight.providers import ProviderAnswer, ProviderCitation
from booklight_embed import register_booklight_routes
from routers.rss import router as rss_router
from services import rss

# Reuse the existing RSS parser, persistence and routes, with fresh files.
rss.RSS_FEEDS_FILE = data_dir / "rss_feeds.json"
rss.RSS_CACHE_FILE = data_dir / "rss_cache.json"
def fixture_feed(url, *args):
    if url != "https://example.org/acceptance.xml":
        raise rss.RssError("验收只使用测试订阅")
    return {"body": b'<rss version="2.0"><channel><title>Acceptance RSS</title><link>https://example.org/</link><item><title>RSS acceptance article</title><link>https://example.org/acceptance-article</link><guid>acceptance</guid><description>Only the summary</description></item></channel></rss>'}
rss._fetch = fixture_feed

def fixture_download(url, *args):
    if url != "https://example.org/acceptance-article":
        raise HTTPException(422, "验收只使用测试文章")
    raw = '<html><head><meta charset="utf-8"><title>RSS 完整正文</title></head><body><article><h1>RSS 完整正文</h1><p>这是通过 RSS 原文链接导入的完整文章，不是订阅摘要。雨水收集可以减少自来水消耗，滤网需要定期维护。</p><p>这份测试材料只用于隔离的浏览器验收，所有存储都位于临时测试目录。</p></article></body></html>'.encode()
    return raw, url, "text/html"
imports.download_public = fixture_download

class FixtureProvider:
    async def generate(self, prompt, **kwargs):
        passages = re.findall(r'\[paragraph_id="([^"]+)"[^\n]*\]\n([^\n]+)', prompt)
        return ProviderAnswer("两份验收材料都讨论雨水收集：可以节约用水，但需要维护与备用水源。", citations=[ProviderCitation(key, text[:32]) for key, text in passages])
ai.get_provider = lambda: FixtureProvider()

@asynccontextmanager
async def lifespan(app):
    await initialize_database()
    async with session_factory() as session:
        ids = []
        for title, body in [("验收材料甲", "雨水收集可以节约自来水，但必须维护屋顶和滤网。"), ("验收材料乙", "雨水收集在旱季会减少，应当保留备用水源。")]:
            draft = await imports.preview_import(session, imports.PreviewRequest(mode="text", title=title, text=body))
            result = await imports.commit_import(session, imports.CommitRequest(draft_id=draft["draft_id"], title=title))
            ids.append(result["id"])
        session.add(Shelf(id="acceptance", library_id="local", name="雨水收集验收"))
        await session.flush()
        session.add_all([ShelfBook(shelf_id="acceptance", book_id=value) for value in ids])
        await session.commit()
    yield
    await close_database()

app = FastAPI(lifespan=lifespan)
register_booklight_routes(app)
app.include_router(rss_router)

@app.get("/__acceptance")
async def identity():
    return {"isolated": True, "data_dir": str(data_dir), "external_services": "fixtures"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
