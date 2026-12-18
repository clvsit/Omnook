"""Shared xAI Chat Completions helpers.

Outbound JSON is locked: search off, no tools, max_completion_tokens, never max_tokens.
status() never sends HTTP to xAI.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx

SERVER_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DOTENV = SERVER_DIR / ".env"
DEFAULT_KEY_ENV = "XAI_API_KEY"
DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4.7"

logger = logging.getLogger(__name__)

_semaphore = asyncio.Semaphore(1)


class XAIError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def read_dotenv_key(name: str, path: Path | None = None) -> str | None:
    """Read a single KEY=VALUE from server/.env. Does not load the whole file."""
    env_path = path or DEFAULT_DOTENV
    if not env_path.is_file():
        return None
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key.strip() != name:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        return value.strip() or None
    return None


def get_api_key(env_name: str = DEFAULT_KEY_ENV, dotenv_path: Path | None = None) -> str | None:
    value = (os.environ.get(env_name) or "").strip()
    if value:
        return value
    return read_dotenv_key(env_name, dotenv_path)


def _novels_settings() -> dict:
    from config import MODEL_CONFIG

    block = MODEL_CONFIG.get("novels") if isinstance(MODEL_CONFIG, dict) else {}
    if not isinstance(block, dict):
        block = {}
    models = MODEL_CONFIG.get("models") if isinstance(MODEL_CONFIG, dict) else {}
    novel_model = models.get("novel") if isinstance(models, dict) else {}
    if not isinstance(novel_model, dict):
        novel_model = {}
    booklight = MODEL_CONFIG.get("booklight") if isinstance(MODEL_CONFIG, dict) else {}
    if not isinstance(booklight, dict):
        booklight = {}

    proxy = (
        str(block.get("httpProxy") or "").strip()
        or str(booklight.get("httpProxy") or "").strip()
        or str(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or os.environ.get("ALL_PROXY") or "").strip()
    )
    enabled = block.get("enabled", True)
    model = str(novel_model.get("model") or DEFAULT_MODEL)
    return {
        "enabled": enabled is not False,
        "http_proxy": proxy or None,
        "api_key_env": str(block.get("apiKeyEnv") or novel_model.get("apiKeyEnv") or DEFAULT_KEY_ENV),
        "model": model,
        "outline_model": str(novel_model.get("outlineModel") or model),
        "base_url": str(novel_model.get("baseUrl") or DEFAULT_BASE_URL).rstrip("/"),
        "max_output_tokens": int(novel_model.get("maxOutputTokens") or 8192),
        "reasoning_effort": str(novel_model.get("reasoningEffort") or "low"),
        "outline_reasoning_effort": str(novel_model.get("outlineReasoningEffort") or "medium"),
    }


def status() -> dict:
    """Local readiness only. Never probes api.x.ai."""
    settings = _novels_settings()
    key = get_api_key(settings["api_key_env"])
    authenticated = bool(key)
    enabled = bool(settings["enabled"])
    available = enabled and authenticated
    proxy = settings["http_proxy"]
    if not enabled:
        message = "Novel Studio 已关闭。"
    elif not authenticated:
        message = f"未检测到 {settings['api_key_env']}。可设系统环境变量，或在 server/.env 写入同名一行（不要加 BOOKLIGHT_ 前缀）。"
    elif proxy:
        message = f"xAI 已就绪（经代理 {proxy}）。"
    else:
        message = "xAI 已就绪。"
    return {
        "enabled": enabled,
        "provider": "xai",
        "available": available,
        "authenticated": authenticated,
        "model": settings["model"],
        "baseUrl": settings["base_url"],
        "message": message,
        "maxConcurrentJobs": 1,
        "hasProxy": bool(proxy),
    }


def build_chat_payload(
    *,
    messages: list[dict[str, Any]],
    model: str,
    max_completion_tokens: int,
    reasoning_effort: str | None = None,
    response_format: dict[str, Any] | None = None,
    stream: bool = False,
    temperature: float | None = None,
) -> dict[str, Any]:
    """Build the locked Chat Completions body. Callers cannot disable search or add tools."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "search_parameters": {"mode": "off"},
        "max_completion_tokens": int(max_completion_tokens),
        "stream": bool(stream),
    }
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    if response_format:
        payload["response_format"] = response_format
    if stream:
        payload["stream_options"] = {"include_usage": True}
    if temperature is not None:
        payload["temperature"] = float(temperature)
    return payload


def decode_stream_data(data: str) -> dict[str, Any] | None:
    """Parse one upstream `data:` payload. Swallows `[DONE]` and reasoning-only chunks."""
    payload = (data or "").strip()
    if not payload or payload == "[DONE]":
        return None
    try:
        obj = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None
    choices = obj.get("choices")
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
    text = delta.get("content") or ""
    if not isinstance(text, str):
        text = ""
    finish_reason = choice.get("finish_reason")
    usage = _usage_from(obj)
    has_usage = any(value is not None for value in usage.values())
    if not text and not finish_reason and not has_usage:
        return None
    return {"text": text, "finish_reason": finish_reason, "usage": usage}


def parse_json_content(content: str) -> dict[str, Any]:
    text = (content or "").strip()
    if not text:
        raise XAIError("模型没有返回内容。", 502)
    if text.startswith("```"):
        lines = text.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise XAIError("模型没有返回可用的 JSON。", 502) from exc
    if not isinstance(parsed, dict):
        raise XAIError("模型返回的 JSON 不是对象。", 502)
    return parsed


def _http_error_message(response: httpx.Response) -> str:
    try:
        data = response.json()
    except Exception:
        data = None
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            message = err.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()
        if isinstance(err, str) and err.strip():
            return err.strip()
        message = data.get("message")
        if isinstance(message, str) and message.strip():
            return message.strip()
    return f"xAI 返回 {response.status_code}。"


def _usage_from(data: dict[str, Any]) -> dict[str, int | None]:
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    details = usage.get("completion_tokens_details") if isinstance(usage.get("completion_tokens_details"), dict) else {}
    return {
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": details.get("reasoning_tokens"),
    }


def _parse_chat_response(response: httpx.Response, payload: dict[str, Any], response_format: dict[str, Any] | None) -> dict[str, Any]:
    if response.status_code >= 400:
        raise XAIError(_http_error_message(response), 502)
    try:
        data = response.json()
    except Exception as exc:
        raise XAIError("xAI 返回了无法解析的响应。", 502) from exc
    if not isinstance(data, dict):
        raise XAIError("xAI 返回了无法解析的响应。", 502)
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise XAIError("xAI 没有返回内容。", 502)
    message = (choices[0] or {}).get("message") if isinstance(choices[0], dict) else {}
    if not isinstance(message, dict):
        message = {}
    if message.get("refusal") or message.get("tool_calls"):
        raise XAIError("模型未返回可用的纯文本结果。", 502)
    content = message.get("content") or ""
    parsed = parse_json_content(content) if response_format else None
    return {
        "content": content,
        "parsed": parsed,
        "finish_reason": choices[0].get("finish_reason") if isinstance(choices[0], dict) else None,
        "model": data.get("model") or payload["model"],
        "usage": _usage_from(data),
    }


async def chat(
    *,
    messages: list[dict[str, Any]],
    response_format: dict[str, Any] | None = None,
    reasoning_effort: str | None = None,
    max_completion_tokens: int | None = None,
    model: str | None = None,
    timeout: float | None = None,
    wait_timeout: float | None = None,
    on_response=None,
    cancel_event: asyncio.Event | None = None,
    settings_override: dict[str, Any] | None = None,
    on_dispatch=None,
) -> dict[str, Any]:
    """Non-streaming Chat Completions. Acquires the process-wide xAI semaphore."""
    if settings_override is None:
        from novel.config import STRUCTURED_TIMEOUT_SECONDS, STRUCTURED_WAIT_SECONDS
        settings = _novels_settings()
    else:
        settings = dict(settings_override)
        STRUCTURED_TIMEOUT_SECONDS = settings.get("timeout_seconds", 120)
        STRUCTURED_WAIT_SECONDS = settings.get("wait_seconds", 60)
    if not settings["enabled"]:
        raise XAIError("AI 服务已关闭。" if settings_override is not None else "Novel Studio 已关闭。", 404)
    key = get_api_key(settings["api_key_env"])
    if not key:
        raise XAIError("AI 凭证未配置。" if settings_override is not None else status()["message"], 503)

    payload = build_chat_payload(
        messages=messages,
        model=model or settings.get("outline_model") or settings["model"],
        max_completion_tokens=int(max_completion_tokens or settings["max_output_tokens"]),
        reasoning_effort=reasoning_effort if reasoning_effort is not None else settings.get("outline_reasoning_effort"),
        response_format=response_format,
        stream=False,
    )
    if "tools" in payload or "tool_choice" in payload or "max_tokens" in payload:
        raise XAIError("内部错误：禁止向 xAI 发送 tools 或 max_tokens。", 500)

    wait = STRUCTURED_WAIT_SECONDS if wait_timeout is None else wait_timeout
    try:
        await asyncio.wait_for(_semaphore.acquire(), timeout=wait)
    except TimeoutError as exc:
        raise XAIError("正在调用模型，请稍后再试。", 409) from exc
    if cancel_event is not None and cancel_event.is_set():
        _semaphore.release()
        raise XAIError("已取消。", 409)

    url = f"{settings['base_url']}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    client_kwargs: dict[str, Any] = {
        "timeout": httpx.Timeout(timeout or STRUCTURED_TIMEOUT_SECONDS, connect=20.0),
        "trust_env": False,
    }
    if settings.get("http_proxy"):
        client_kwargs["proxy"] = settings["http_proxy"]

    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            try:
                if on_dispatch is not None:
                    on_dispatch()
                if on_response is None and cancel_event is None:
                    response = await asyncio.wait_for(client.post(url, json=payload, headers=headers), timeout=timeout or STRUCTURED_TIMEOUT_SECONDS)
                else:
                    async with client.stream("POST", url, json=payload, headers=headers) as streamed:
                        if on_response is not None:
                            on_response(streamed)
                        if cancel_event is not None and cancel_event.is_set():
                            raise XAIError("已取消。", 409)
                        raw = await streamed.aread()
                        if cancel_event is not None and cancel_event.is_set():
                            raise XAIError("已取消。", 409)
                        response = httpx.Response(
                            streamed.status_code,
                            content=raw,
                            headers=streamed.headers,
                            request=streamed.request,
                        )
            except (httpx.TimeoutException, TimeoutError) as exc:
                if cancel_event is not None and cancel_event.is_set():
                    raise XAIError("已取消。", 409) from exc
                raise XAIError("xAI 请求超时。", 504) from exc
            except httpx.RequestError as exc:
                if cancel_event is not None and cancel_event.is_set():
                    raise XAIError("已取消。", 409) from exc
                raise XAIError("无法连接到 xAI。", 502) from exc
        return _parse_chat_response(response, payload, response_format)
    finally:
        _semaphore.release()


def _prepare_request(
    *,
    messages: list[dict[str, Any]],
    response_format: dict[str, Any] | None,
    reasoning_effort: str | None,
    max_completion_tokens: int | None,
    model: str | None,
    stream: bool,
    temperature: float | None,
) -> tuple[dict[str, Any], dict[str, Any], str, dict[str, str], dict[str, Any]]:
    settings = _novels_settings()
    if not settings["enabled"]:
        raise XAIError("Novel Studio 已关闭。", 404)
    key = get_api_key(settings["api_key_env"])
    if not key:
        raise XAIError(status()["message"], 503)
    payload = build_chat_payload(
        messages=messages,
        model=model or (settings.get("outline_model") if not stream else settings["model"]) or settings["model"],
        max_completion_tokens=int(max_completion_tokens or settings["max_output_tokens"]),
        reasoning_effort=reasoning_effort,
        response_format=response_format,
        stream=stream,
        temperature=temperature,
    )
    if "tools" in payload or "tool_choice" in payload or "max_tokens" in payload:
        raise XAIError("内部错误：禁止向 xAI 发送 tools 或 max_tokens。", 500)
    url = f"{settings['base_url']}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    client_kwargs: dict[str, Any] = {
        "trust_env": False,
    }
    if settings.get("http_proxy"):
        client_kwargs["proxy"] = settings["http_proxy"]
    return settings, payload, url, headers, client_kwargs


async def stream_chat(
    *,
    messages: list[dict[str, Any]],
    reasoning_effort: str | None = "low",
    max_completion_tokens: int | None = None,
    model: str | None = None,
    temperature: float | None = 0.85,
    timeout: float | None = None,
    wait_timeout: float | None = None,
    on_response=None,
    cancel_event: asyncio.Event | None = None,
):
    """Streaming Chat Completions. Yields {text, finish_reason, usage}. Swallows [DONE] and reasoning."""
    from novel.config import CHAPTER_STREAM_TIMEOUT_SECONDS, STRUCTURED_WAIT_SECONDS

    settings, payload, url, headers, client_kwargs = _prepare_request(
        messages=messages,
        response_format=None,
        reasoning_effort="low" if reasoning_effort is None else reasoning_effort,
        max_completion_tokens=max_completion_tokens,
        model=model,
        stream=True,
        temperature=temperature,
    )
    client_kwargs["timeout"] = httpx.Timeout(timeout or CHAPTER_STREAM_TIMEOUT_SECONDS, connect=20.0)
    wait = STRUCTURED_WAIT_SECONDS if wait_timeout is None else wait_timeout
    try:
        await asyncio.wait_for(_semaphore.acquire(), timeout=wait)
    except TimeoutError as exc:
        raise XAIError("正在调用模型，请稍后再试。", 409) from exc

    response = None
    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            try:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    if on_response is not None:
                        on_response(response)
                    if response.status_code >= 400:
                        raw = (await response.aread()).decode("utf-8", errors="replace")
                        try:
                            data = json.loads(raw)
                        except json.JSONDecodeError:
                            data = None
                        fake = httpx.Response(response.status_code, json=data if isinstance(data, dict) else None)
                        raise XAIError(_http_error_message(fake) if isinstance(data, dict) else f"xAI 返回 {response.status_code}。", 502)
                    async for line in response.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            break
                        if not line:
                            continue
                        stripped = line.strip()
                        if stripped.startswith(":"):
                            continue
                        if not stripped.startswith("data:"):
                            continue
                        decoded = decode_stream_data(stripped[5:])
                        if decoded is None:
                            continue
                        yield decoded
            except httpx.TimeoutException as exc:
                if cancel_event is not None and cancel_event.is_set():
                    return
                raise XAIError("xAI 请求超时。", 504) from exc
            except httpx.RequestError as exc:
                if cancel_event is not None and cancel_event.is_set():
                    return
                raise XAIError("无法连接到 xAI。", 502) from exc
    finally:
        _semaphore.release()
