"""本地多媒体 + QuestDay + Booklight + Novel Studio 统一 FastAPI 服务。

媒体接口挂在 /api/*，QuestDay 与 Booklight 共享 /api/v1/*，小说接口挂在 /api/novels/*。
"""

from time import perf_counter

_started = _last = perf_counter()


def _mark(stage):
    global _last
    now = perf_counter()
    print(f"[startup] {stage}: {(now - _last)*1000:.1f} ms | total {(now - _started)*1000:.1f} ms", flush=True)
    _last = now


from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
_mark("FastAPI imports")

from booklight_embed import register_booklight_routes, start_booklight, stop_booklight
_mark("Booklight imports")
from novel.routes import register_novel_routes, start_novel, stop_novel
_mark("Novel imports")
from quest.routes import register_quest_routes
from routers import article, asr, audio, bookmark, comic, home, image, prompt, rss, rss_ai, rss_papers, search, tools, video, video_quiz
from services import bookmark as bookmark_service
from services import rss as rss_service
from services import rss_ai as rss_ai_service
from services import rss_papers as rss_papers_service
_mark("remaining imports")


@asynccontextmanager
async def lifespan(_: FastAPI):
    _mark("wait for lifespan")
    await start_booklight()
    _mark("Booklight DB")
    await start_novel()
    _mark("Novel DB and recovery")
    rss_service.start_scheduler()
    _mark("RSS scheduler")
    await rss_ai_service.start()
    _mark("RSS AI recovery")
    await rss_papers_service.start()
    _mark("RSS papers recovery")
    bookmark_service.start_thumbnail_warmup()
    _mark("thumbnail thread launched, init complete")
    try:
        yield
    finally:
        bookmark_service.stop_thumbnail_warmup()
        rss_service.stop_scheduler()
        await rss_papers_service.stop()
        await rss_ai_service.stop()
        await stop_novel()
        await stop_booklight()


app = FastAPI(title="Omnook 本地服务", version="1.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(video.router)
app.include_router(tools.router)
app.include_router(image.router)
app.include_router(comic.router)
app.include_router(audio.router)
app.include_router(video_quiz.router)
app.include_router(article.router)
app.include_router(prompt.router)
app.include_router(bookmark.router)
app.include_router(asr.router)
app.include_router(rss.router)
app.include_router(rss_ai.router)
app.include_router(rss_papers.router)
app.include_router(search.router)
app.include_router(home.router)
register_quest_routes(app)
register_booklight_routes(app)
register_novel_routes(app)
_mark("app and routes")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
