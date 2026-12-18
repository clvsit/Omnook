"""Read-only source diagnostics; proxy probes do not change the production downloader."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlencode

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
output = ROOT / "data" / "booklight-acceptance"
run_dir = Path(tempfile.mkdtemp(prefix="sources-", dir=output))
os.environ["BOOKLIGHT_DATA_DIR"] = str(run_dir)
from booklight.config import get_settings
from booklight.epub import parse_epub
from booklight.grok import get_grok_provider
from booklight.imports import extract_article
from booklight.web_content import download_public
import httpx

async def main():
    report = {"production_download_uses_proxy": False}
    status = await get_grok_provider().status()
    report["ai_status"] = {key: status[key] for key in ("provider", "available", "authenticated", "model")}
    urls = {
        "wikisource_search": "https://zh.wikisource.org/w/api.php?" + urlencode({"action":"query","list":"search","srsearch":"岳陽樓記","format":"json"}),
        "wikisource_parse": "https://zh.wikisource.org/w/api.php?" + urlencode({"action":"parse","page":"岳陽樓記","prop":"text","format":"json"}),
        "gutendex_search": "https://gutendex.com/books/?" + urlencode({"search":"Alice's Adventures in Wonderland","mime_type":"application/epub+zip"}),
    }
    async with httpx.AsyncClient(proxy=get_settings().http_proxy, trust_env=False, timeout=25, follow_redirects=True) as client:
        async def probe(name, url):
            try:
                response = await client.get(url)
                info = {"http_status": response.status_code}
                if response.status_code == 200:
                    data = response.json()
                    if name == "gutendex_search":
                        info["results"] = len(data.get("results", []))
                        item = data["results"][0]
                        info["first_title"] = item["title"]
                        # Test the same public EPUB directly, independent of catalog connectivity.
                        epub_url = item["formats"]["application/epub+zip"]
                        try:
                            raw, final, _ = await asyncio.to_thread(download_public, epub_url, 100*1024*1024)
                            epub_path = run_dir / "gutenberg.epub"
                            epub_path.write_bytes(raw)
                            book = parse_epub(epub_path)
                            info["direct_epub"] = {"ok":True,"title":book.title,"chapters":len(book.chapters),"bytes":len(raw),"sample":book.chapters[0].paragraphs[:2]}
                        except Exception as exc:
                            info["direct_epub"] = {"ok":False,"error":getattr(exc,"detail",type(exc).__name__)}
                    elif name == "wikisource_search":
                        info["results"] = len(data.get("query",{}).get("search",[]))
                    elif "parse" in data:
                        raw = ('<html><meta charset="utf-8"><article>'+data["parse"]["text"]["*"]+'</article></html>').encode()
                        article = extract_article(raw,url)
                        info["extracted_chars"] = len(article["text"])
                        info["expected_quote_present"] = "先天下之憂而憂" in article["text"]
                report[name+"_via_proxy"] = info
            except Exception as exc:
                report[name+"_via_proxy"] = {"error":getattr(exc,"detail",type(exc).__name__)}
        await asyncio.gather(*(probe(name,url) for name,url in urls.items()))
    (run_dir / "results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("REPORT",run_dir / "results.json")

asyncio.run(main())
