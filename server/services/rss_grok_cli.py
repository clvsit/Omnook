"""Headless Grok CLI summarizer. Used when Novel Studio has no XAI API key but grok is logged in."""
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from services.xai_client import XAIError

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["overview", "keyPoints", "limitations"],
    "properties": {
        "overview": {"type": "string"},
        "keyPoints": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
}

_DISALLOWED_TOOLS = ",".join([
    "run_terminal_cmd", "web_search", "web_fetch", "search_replace", "read_file", "grep",
    "list_dir", "write", "str_replace", "image_gen", "image_edit", "image_to_video", "reference_to_video",
])


def grok_home() -> Path:
    return Path(os.environ.get("GROK_HOME") or Path.home() / ".grok")


def grok_executable() -> Path | None:
    home_bin = grok_home() / "bin" / ("grok.exe" if os.name == "nt" else "grok")
    if home_bin.is_file():
        return home_bin
    found = shutil.which("grok")
    return Path(found) if found else None


def cli_status() -> dict:
    executable = grok_executable()
    if executable is None:
        return {"available": False, "message": "未找到本机 Grok，也没有 XAI_API_KEY。请安装并登录 Grok，或配置写小说所用的密钥。"}
    if not (grok_home() / "auth.json").is_file():
        return {"available": False, "message": "Grok 尚未登录，请先执行 grok login，或配置 XAI_API_KEY。"}
    return {"available": True, "message": "未配置 XAI_API_KEY，改为调用本机已登录的 Grok。", "executable": str(executable)}


def _parse_stdout(stdout: str, direct_key: str = "overview") -> dict:
    raw = (stdout or "").strip()
    if not raw:
        raise XAIError("Grok 没有返回内容。", 502)
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError:
        envelope = raw
    if isinstance(envelope, dict) and direct_key in envelope:
        return envelope
    text = envelope.get("text") if isinstance(envelope, dict) else envelope
    if not isinstance(text, str) or not text.strip():
        raise XAIError("Grok 没有返回可用的 JSON。", 502)
    snippet = text.strip()
    if snippet.startswith("```"):
        lines = snippet.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        snippet = "\n".join(lines).strip()
    try:
        parsed = json.loads(snippet)
    except json.JSONDecodeError as exc:
        raise XAIError("Grok 没有返回可用的 JSON。", 502) from exc
    if not isinstance(parsed, dict):
        raise XAIError("Grok 返回的 JSON 不是对象。", 502)
    return parsed


def _cli_args(executable: str, prompt_path: Path, system_prompt: str, runtime: Path, model: str, schema: str | None = None) -> list[str]:
    args = [
        executable,
        "--prompt-file", str(prompt_path),
        "--system-prompt-override", system_prompt,
        "--output-format", "json",
        "--max-turns", "1",
        "--no-subagents",
        "--disable-web-search",
        "--verbatim",
        "--permission-mode", "dontAsk",
        "--disallowed-tools", _DISALLOWED_TOOLS,
        "--cwd", str(runtime),
        "-m", model,
    ]
    if schema:
        args[5:5] = ["--json-schema", schema]
    return args


def _cli_environment(proxy: str | None) -> dict[str, str]:
    environment = os.environ.copy()
    environment["GROK_HOME"] = str(grok_home())
    if proxy and str(proxy).strip():
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
            environment[key] = str(proxy).strip()
    return environment


def _cleanup_runtime(prompt_path: Path, runtime: Path) -> None:
    prompt_path.unlink(missing_ok=True)
    try:
        runtime.rmdir()
    except OSError:
        pass


def _raise_for_status(process: asyncio.subprocess.Process, stderr: bytes) -> None:
    if process.returncode == 0:
        return
    detail = stderr.decode("utf-8", errors="replace").casefold()
    if any(word in detail for word in ("login", "auth", "unauthorized", "401")):
        raise XAIError("Grok 尚未登录，请先执行 grok login。", 503)
    raise XAIError("本机 Grok 调用失败，请稍后重试。", 502)


async def _invoke(args: list[str], runtime: Path, environment: dict[str, str], timeout: float, cancel_event: asyncio.Event | None = None, timeout_message: str = "xAI 请求超时。"):
    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(runtime),
            env=environment,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            creationflags=creation_flags,
        )
        stdout, stderr = await _wait_process(process, timeout, cancel_event, timeout_message)
    except asyncio.CancelledError:
        if process is not None:
            await _kill(process)
        raise
    return process, stdout, stderr


async def _wait_process(process: asyncio.subprocess.Process, timeout: float, cancel_event: asyncio.Event | None, timeout_message: str):
    communicate = asyncio.create_task(process.communicate())
    cancel_task = asyncio.create_task(cancel_event.wait()) if cancel_event is not None else None
    try:
        waiting = {communicate} if cancel_task is None else {communicate, cancel_task}
        done, _pending = await asyncio.wait(waiting, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
        if communicate in done:
            return communicate.result()
        communicate.cancel()
        await _kill(process)
        if cancel_event is not None and cancel_event.is_set():
            raise XAIError("已取消。", 409)
        raise XAIError(timeout_message, 504)
    finally:
        if cancel_task is not None:
            cancel_task.cancel()


async def _kill(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return
    if os.name == "nt":
        await asyncio.to_thread(
            subprocess.run,
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=False,
        )
    else:
        process.kill()
    try:
        await process.communicate()
    except Exception:
        pass


async def summarize(source: dict, settings: dict, system_prompt: str, on_dispatch) -> dict:
    return await structured(source, settings, system_prompt, SCHEMA, on_dispatch)


def text_from_stdout(stdout: str) -> str:
    raw = (stdout or "").strip()
    if not raw:
        raise XAIError("Grok 没有返回内容。", 502)
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(envelope, dict):
        text = envelope.get("text")
        if isinstance(text, str) and text.strip():
            return text.strip()
    if isinstance(envelope, str) and envelope.strip():
        return envelope.strip()
    raise XAIError("Grok 没有返回内容。", 502)


async def complete_text(system_prompt: str, user_text: str, cancel_event: asyncio.Event | None = None) -> tuple[str, str]:
    """Run a single local Grok turn and return the answer text. Does not call the xAI HTTP API."""
    executable = grok_executable()
    if executable is None:
        raise XAIError("未找到本机 Grok。请安装 Grok 并执行 grok login。", 503)
    if not (grok_home() / "auth.json").is_file():
        raise XAIError("Grok 尚未登录，请先在本机执行 grok login。", 503)
    from services.xai_client import _novels_settings

    settings = _novels_settings()
    model = str(settings.get("model") or "grok-4.7")
    runtime = Path(tempfile.mkdtemp(prefix="article-grok-"))
    prompt_path = runtime / "prompt.txt"
    prompt_path.write_text(user_text, encoding="utf-8")
    args = _cli_args(str(executable), prompt_path, system_prompt, runtime, model)
    try:
        process, stdout, stderr = await _invoke(
            args, runtime, _cli_environment(settings.get("http_proxy")), 180, cancel_event, "本机 Grok 超时。"
        )
    finally:
        _cleanup_runtime(prompt_path, runtime)
    _raise_for_status(process, stderr)
    return text_from_stdout(stdout.decode("utf-8", errors="replace")), model


async def structured(source: dict, settings: dict, system_prompt: str, schema: dict, on_dispatch, direct_key="overview") -> dict:
    probe = cli_status()
    if not probe["available"]:
        raise XAIError(probe["message"], 503)
    runtime = Path(tempfile.mkdtemp(prefix="rss-grok-"))
    prompt_path = runtime / "prompt.txt"
    prompt_path.write_text(json.dumps({"sourceData": source}, ensure_ascii=False), encoding="utf-8")
    model = str(settings.get("model") or "grok-4.7")
    args = _cli_args(probe["executable"], prompt_path, system_prompt, runtime, model, json.dumps(schema, ensure_ascii=False))
    try:
        on_dispatch()
        process, stdout, stderr = await _invoke(
            args, runtime, _cli_environment(settings.get("http_proxy")), float(settings.get("timeout_seconds") or 120)
        )
    finally:
        _cleanup_runtime(prompt_path, runtime)
    _raise_for_status(process, stderr)
    return {
        "parsed": _parse_stdout(stdout.decode("utf-8", errors="replace"), direct_key),
        "finish_reason": "stop",
        "model": settings.get("model") or "grok",
        "usage": {},
    }
