"""Manual, cancellable RSS summarization. Reads never initiate model requests."""
import asyncio
import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from pydantic import ValidationError

from config import DATA_DIR, MODEL_CONFIG
from models.rss_ai import SummaryResult
from services import rss, rss_grok_cli, xai_client
from services.ai_provider import GrokSummaryProvider, SYSTEM_PROMPT
from services.rss_ai_store import SummaryStore, StoreError, ACTIVE

store = SummaryStore(DATA_DIR / "rss_ai.sqlite3")
provider = GrokSummaryProvider()
_tasks: dict[str, asyncio.Task] = {}
_slot = asyncio.Semaphore(1)
_maintenance_task = None
PROMPT_VERSION = "rss-summary-v1"
EXTRACTOR_VERSION = "visible-text-v1"


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def settings():
    """RSS limits stay local. Grok endpoint, model, key, and proxy follow Novel Studio unless rssAi overrides them."""
    raw = MODEL_CONFIG.get("rssAi", {})
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("Invalid RSS AI configuration")
    novel = xai_client._novels_settings()

    def bounded(name, default, minimum, maximum):
        value = int(raw.get(name, default))
        if not minimum <= value <= maximum:
            raise ValueError(name)
        return value
    base = str(raw.get("baseUrl") or novel.get("base_url") or "https://api.x.ai/v1").rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Invalid provider address")
    if "enabled" in raw:
        enabled = raw.get("enabled") is True
    else:
        enabled = bool(novel.get("enabled"))
    if "httpProxy" in raw:
        proxy = raw.get("httpProxy") or None
    else:
        proxy = novel.get("http_proxy") or None
    result = {
        "enabled": enabled,
        "provider": raw.get("provider", "grok_api"),
        "model": str(raw.get("model") or "").strip() or str(novel.get("model") or "").strip(),
        "base_url": base, "api_key_env": str(raw.get("apiKeyEnv") or novel.get("api_key_env") or "XAI_API_KEY"),
        "http_proxy": proxy,
        "timeout_seconds": bounded("timeoutSeconds", 120, 5, 300),
        "wait_seconds": bounded("queueTimeoutSeconds", 60, 1, 120),
        "max_input_chars": bounded("maxInputChars", 12000, 80, 12000),
        "min_input_chars": bounded("minInputChars", 80, 20, 1000),
        "max_output_tokens": bounded("maxOutputTokens", 1200, 256, 4096),
        "context_tokens": bounded("contextTokens", 32768, 8192, 2000000),
        "daily_limit": bounded("dailyRequestLimit", 50, 1, 10000),
        "max_pending": bounded("maxQueuedJobs", 5, 1, 20),
        "allowed_origins": raw.get("allowedOrigins", []),
    }
    if result["provider"] != "grok_api" or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", result["api_key_env"]):
        raise ValueError("Unsupported provider configuration")
    if xai_client.get_api_key(result["api_key_env"]):
        result["transport"] = "api"
        result["cli_message"] = ""
    else:
        probe = rss_grok_cli.cli_status()
        result["transport"] = "cli" if probe["available"] else "none"
        result["cli_message"] = probe["message"]
    result["consent_token"] = digest([result["provider"], parsed.netloc, parsed.path])
    result["fingerprint"] = digest([result["provider"], base, result["model"], result["transport"]])
    return result


def status():
    try:
        config = settings()
    except (ValueError, TypeError):
        return {"enabled": False, "available": False, "reasonCode": "invalid_config", "message": "RSS AI 配置无效，请联系管理员。"}
    if not config["enabled"]:
        code, message = "disabled", "AI 总结已关闭。它与写小说共用 Grok，可打开 novels.enabled，或单独设置 rssAi.enabled。"
    elif not config["model"]:
        code, message = "missing_model", "未找到 Grok 模型。请在 models.novel.model 中配置，与写小说相同。"
    elif config["transport"] == "none":
        code, message = "missing_key", config["cli_message"] or "AI 凭证未配置，请在服务器设置对应环境变量。"
    elif config["transport"] == "cli":
        code, message = "ready", config["cli_message"]
    else:
        code, message = "ready", "与写小说相同，直接调用 Grok。模型权限和网络连通性在实际总结时验证。"
    provider = "grok" if config["transport"] == "cli" else config["provider"]
    destination = "本机 Grok" if config["transport"] == "cli" else urlparse(config["base_url"]).hostname
    return {"enabled": config["enabled"], "available": code == "ready", "reasonCode": code, "message": message,
            "provider": provider, "model": config["model"], "destination": destination,
            "consentToken": config["consent_token"], "limits": {"maxConcurrentJobs": 1, "maxQueuedJobs": config["max_pending"],
            "dailyRequests": config["daily_limit"], "maxInputChars": config["max_input_chars"]}}


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.ignored = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "iframe"}:
            self.ignored += 1
        if not self.ignored and tag in {"p", "div", "br", "li", "pre", "h1", "h2", "h3", "tr", "blockquote"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "iframe"} and self.ignored:
            self.ignored -= 1
        elif not self.ignored and tag in {"p", "div", "li", "pre", "h1", "h2", "h3", "tr", "blockquote"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def visible_text(value):
    parser = VisibleText()
    parser.feed(value or "")
    return "\n".join(line for raw in "".join(parser.parts).splitlines() if (line := " ".join(raw.split())))


def prepare(item_id, config):
    item = rss.get_item(item_id)
    body = visible_text(item.get("contentHtml", ""))
    summary = visible_text(item.get("summary", ""))
    text = body or summary
    scope = "rss_content" if body and " ".join(body.split()) != " ".join(summary.split()) else "rss_summary"
    source = {"title": item["title"][:500], "sourceName": item["feedName"][:200], "text": text}
    source_hash = digest({**source, "summary": summary, "inputScope": scope})
    sufficient = len(re.sub(r"\s", "", text)) >= config["min_input_chars"]
    if len(text) > config["max_input_chars"]:
        cut = text[:config["max_input_chars"]]
        boundary = cut.rfind("\n")
        source["text"] = cut[:boundary] if boundary >= len(cut) * .8 else cut
    # UTF-8 byte count plus conservative message/schema overhead bounds input tokens.
    budget = config["context_tokens"] - config["max_output_tokens"] - 4096 - len(SYSTEM_PROMPT.encode())
    while len(json.dumps(source, ensure_ascii=False).encode()) > budget and source["text"]:
        source["text"] = source["text"][:max(0, len(source["text"]) * 3 // 4)]
    if len(re.sub(r"\s", "", source["text"])) < config["min_input_chars"]:
        sufficient = False
    truncated = source["text"] != text
    variant = digest([config["fingerprint"], "zh-CN", PROMPT_VERSION, EXTRACTOR_VERSION,
                      config["max_input_chars"], config["max_output_tokens"], config["context_tokens"], config["min_input_chars"]])
    key = digest([item_id, source_hash, variant])
    metadata = {"sourceHash": source_hash, "provider": config["provider"], "model": config["model"],
                "inputScope": scope, "truncated": truncated, "promptVersion": PROMPT_VERSION}
    return {"source": source, "metadata": metadata, "cache_key": key, "variant": variant, "sufficient": sufficient}


def public_job(job):
    if not job:
        return None
    return {key: value for key, value in job.items() if key not in {"cacheKey", "variant", "metadata"}}


def get_summary(item_id):
    try:
        config = settings()
    except (TypeError, ValueError):
        # Keep the read endpoint useful even with invalid administrator configuration.
        rss.get_item(item_id)
        cached, _ = store.read_summary(item_id, "")
        return {"success": True, "summary": cached, "stale": bool(cached), "job": public_job(store.latest_job(item_id)),
                "inputScope": None, "sufficient": False, "truncated": False}
    prepared = prepare(item_id, config)
    cached, stale = store.read_summary(item_id, prepared["cache_key"])
    return {"success": True, "summary": cached, "stale": stale, "job": public_job(store.latest_job(item_id)),
            "inputScope": prepared["metadata"]["inputScope"], "truncated": prepared["metadata"]["truncated"], "sufficient": prepared["sufficient"]}


async def submit(item_id, request):
    if not request.consent:
        raise StoreError("consent_required", "请先确认将文章内容发送至 AI 服务。", 422)
    available = status()
    if not available["available"]:
        raise StoreError(available["reasonCode"], available["message"], 503)
    config = settings()
    if request.consentToken != config["consent_token"]:
        raise StoreError("consent_changed", "AI 服务配置已变化，请重新确认外发对象。", 422)
    prepared = prepare(item_id, config)
    if not prepared["sufficient"]:
        raise StoreError("insufficient_content", "当前内容不足，无法可靠总结。", 422)
    day = (datetime.now(timezone.utc) + timedelta(hours=8)).date().isoformat()
    created, job = store.reserve(item_id, prepared["cache_key"], prepared["variant"], prepared["metadata"],
                                force=request.force, day=day, limit=config["daily_limit"], max_pending=config["max_pending"])
    if "summary" in job:
        return 200, {"success": True, "stale": False, **job}
    if created:
        task = asyncio.create_task(_run(job, prepared, config), name=f"rss-ai-{job['id']}")
        _tasks[job["id"]] = task
        task.add_done_callback(lambda done: _tasks.pop(job["id"], None))
    return 202, {"success": True, "cacheHit": False, "job": public_job(job)}


async def _run(job, prepared, config):
    started = time.monotonic()
    acquired = False
    try:
        await asyncio.wait_for(_slot.acquire(), timeout=config["wait_seconds"])
        acquired = True
        remaining = config["wait_seconds"] - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError
        call_config = {**config, "wait_seconds": remaining}
        def dispatch():
            current_settings = settings()
            if prepare(job["itemId"], current_settings)["cache_key"] != prepared["cache_key"] or not current_settings["enabled"]:
                raise StoreError("content_changed", "文章或模型配置已变化，请重新生成。", 409)
            if not store.dispatch(job["id"]):
                raise asyncio.CancelledError
        response = await provider.summarize(prepared["source"], call_config, dispatch)
        if response.get("finish_reason") != "stop":
            raise ValueError("Incomplete output")
        validated = SummaryResult.model_validate(response.get("parsed"))
        current_settings = settings()
        if prepare(job["itemId"], current_settings)["cache_key"] != prepared["cache_key"] or not current_settings["enabled"]:
            store.finish(job["id"], "discarded", error_code="content_changed", message="文章或模型配置已变化，本次结果已丢弃。")
        else:
            usage = response.get("usage") or {}
            usage = {key: value for key, value in usage.items() if key in {"prompt_tokens", "completion_tokens", "reasoning_tokens"} and isinstance(value, int) and value >= 0}
            store.finish(job["id"], "succeeded", result=validated.model_dump(), usage=usage)
    except asyncio.CancelledError:
        store.finish(job["id"], "cancelled", error_code="cancelled", message="任务已取消，已外发请求仍可能计费。")
    except TimeoutError:
        store.finish(job["id"], "failed", error_code="queue_timeout", message="排队等待超时，请稍后重试。")
    except KeyError:
        store.finish(job["id"], "discarded", error_code="item_deleted", message="文章已删除，本次结果已丢弃。")
    except StoreError as exc:
        store.finish(job["id"], "discarded", error_code=exc.code, message=exc.message)
    except xai_client.XAIError as exc:
        code, message = ("queue_timeout", "等待模型超时，请稍后重试。") if exc.status_code == 409 else (
            ("provider_timeout", "模型调用超时，请手动重试。") if exc.status_code == 504 else ("provider_error", "AI 服务调用失败，请检查配置或稍后重试。"))
        store.finish(job["id"], "failed", error_code=code, message=message)
    except (ValidationError, ValueError, TypeError):
        store.finish(job["id"], "failed", error_code="invalid_output", message="模型未返回完整、有效的总结，请手动重试。")
    except Exception:
        store.finish(job["id"], "failed", error_code="internal_error", message="总结暂时不可用，请稍后重试。")
    finally:
        if acquired:
            _slot.release()


async def cancel(job_id):
    store.read_job(job_id)
    changed = store.finish(job_id, "cancelled", error_code="cancelled", message="任务已取消，已外发请求仍可能计费。")
    if changed and job_id in _tasks:
        _tasks[job_id].cancel()
    return public_job(store.read_job(job_id))


async def _maintenance():
    while True:
        try:
            if store.path.exists():
                ids = {row["id"] for row in await asyncio.to_thread(lambda: rss._read_cache()["items"])}
                await asyncio.to_thread(store.cleanup, ids)
        except Exception:
            pass  # Cleanup must not interrupt reading or model tasks.
        await asyncio.sleep(3600)


async def start():
    global _maintenance_task
    store.recover()
    if _maintenance_task is None or _maintenance_task.done():
        _maintenance_task = asyncio.create_task(_maintenance(), name="rss-ai-cleanup")


async def stop():
    global _maintenance_task
    tasks = list(_tasks.values())
    for task in tasks:
        task.cancel()
    if _maintenance_task:
        _maintenance_task.cancel()
        tasks.append(_maintenance_task)
    await asyncio.gather(*tasks, return_exceptions=True)
    _tasks.clear()
    _maintenance_task = None
