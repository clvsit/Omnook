"""Live acceptance using only a fresh temporary library and synthetic AI material."""
import asyncio
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
output = ROOT / "data" / "booklight-acceptance"
output.mkdir(parents=True, exist_ok=True)
run_dir = Path(tempfile.mkdtemp(prefix="live-", dir=output))
os.environ["BOOKLIGHT_DATA_DIR"] = str(run_dir)
os.environ["BOOKLIGHT_DATABASE_URL"] = f"sqlite+aiosqlite:///{(run_dir / 'booklight.db').as_posix()}"
os.environ["BOOKLIGHT_AI_RUNTIME_DIR"] = str(run_dir / "ai-runtime")

from booklight import ai, imports, sources, topics
from booklight.config import get_settings
from booklight.database import initialize_database, close_database, session_factory
from booklight.models import Shelf, ShelfBook

report = {"run_dir": str(run_dir), "checks": {}}

async def check(name, action):
    start = time.monotonic()
    try:
        result = await action()
        report["checks"][name] = {"ok": True, "seconds": round(time.monotonic() - start, 1), **result}
    except Exception as exc:
        report["checks"][name] = {"ok": False, "seconds": round(time.monotonic() - start, 1), "error": getattr(exc, "detail", type(exc).__name__)}
    print(name, json.dumps(report["checks"][name], ensure_ascii=False), flush=True)
    (run_dir / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

async def article(url, expected):
    async with session_factory() as session:
        draft = await imports.preview_import(session, imports.PreviewRequest(mode="url", url=url))
        assert expected in draft["excerpt"], "Expected text missing from extraction"
        saved = await imports.commit_import(session, imports.CommitRequest(draft_id=draft["draft_id"], title=draft["title"], author=draft["author"]))
        return {"title": draft["title"], "excerpt_chars": len(draft["excerpt"]), "sample": draft["excerpt"][:220], "book_id": saved["id"]}

async def source(which, query):
    result = await sources.search(query, which, 1)
    assert result["items"], "Search returned no items"
    info = {"count": len(result["items"]), "first_title": result["items"][0]["title"]}
    if which == "gutenberg":
        item = result["items"][0]
        async with session_factory() as session:
            draft = await imports.preview_import(session, imports.PreviewRequest(mode="url", url=item["url"]))
            assert draft["kind"] == "book" and draft["chapter_count"] > 0
            saved = await imports.commit_import(session, imports.CommitRequest(draft_id=draft["draft_id"], title=draft["title"], author=draft["author"]))
            info.update(chapters=draft["chapter_count"], book_id=saved["id"])
    return info

async def cross_book():
    provider = ai.get_provider()
    status = await provider.status()
    report["ai"] = {key: status.get(key) for key in ("provider", "available", "authenticated", "model")}
    ids = []
    async with session_factory() as session:
        for title, text in [
            ("验收材料甲", "虚构的青禾城进行了雨水收集试验。甲组报告：雨水收集将每月自来水用量从100吨降低到80吨；但需要定期清理屋顶和滤网。"),
            ("验收材料乙", "虚构的青禾城进行了雨水收集试验。乙组报告：雨水收集只适合浇灌，不可直接饮用；旱季收集量下降，应保留自来水备用。这两份材料都是软件验收用的虚构文本。"),
        ]:
            draft = await imports.preview_import(session, imports.PreviewRequest(mode="text", title=title, text=text))
            ids.append((await imports.commit_import(session, imports.CommitRequest(draft_id=draft["draft_id"], title=title)))["id"])
        shelf = Shelf(id="acceptance-topic", library_id="local", name="虚构雨水收集验收")
        session.add(shelf)
        await session.flush()
        session.add_all([ShelfBook(shelf_id=shelf.id, book_id=value) for value in ids])
        await session.commit()
        result = await topics.ask_topic(shelf.id, topics.TopicQuestion(question="比较两份材料中雨水收集的好处与限制，每份材料分别引用一条原文。", book_ids=ids), session)
        (run_dir / "ai-answer.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        assert result["answer"] and len({cite["book_id"] for cite in result["citations"]}) == 2, "Answer did not include verified citations from both materials"
        history = await topics.history(shelf.id, session)
        assert history["items"][0]["id"] == result["id"]
        return {"answer_chars": len(result["answer"]), "verified_citations": len(result["citations"]), "selected_materials": len(ids)}

async def network():
    from urllib.parse import urlsplit
    import httpx
    proxy = get_settings().http_proxy
    result = {"download_uses_proxy": False, "configured_ai_proxy": bool(proxy)}
    if proxy:
        parts = urlsplit(proxy)
        try:
            connection = await asyncio.to_thread(socket.create_connection, (parts.hostname, parts.port or 80), 4)
            connection.close()
            result["proxy_reachable"] = True
        except OSError:
            result["proxy_reachable"] = False
        async with httpx.AsyncClient(proxy=proxy, trust_env=False, timeout=20) as client:
            for host in ("zh.wikisource.org", "gutendex.com"):
                try:
                    response = await client.get(f"https://{host}/")
                    result[f"{host}_via_proxy"] = response.status_code
                except Exception as exc:
                    result[f"{host}_via_proxy"] = type(exc).__name__
    return result

async def main():
    await initialize_database()
    try:
        await asyncio.gather(
            check("web_article", lambda: article("https://docs.python.org/3/tutorial/controlflow.html", "for")),
            check("wikisource_search", lambda: source("wikisource", "岳陽樓記")),
            check("wikisource_import", lambda: article("https://zh.wikisource.org/wiki/岳陽樓記", "先天下之憂而憂")),
            check("gutendex_epub", lambda: source("gutenberg", "Alice's Adventures in Wonderland")),
            check("network", network),
            check("real_ai_cross_book", cross_book),
        )
    finally:
        await close_database()
    print("REPORT", run_dir / "results.json", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
    sys.exit(0 if all(item["ok"] for item in report["checks"].values()) else 1)
