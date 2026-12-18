import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from .config import get_settings
from .providers import ProviderAnswer, ProviderCitation

OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "paragraph_id": {"type": "string"},
                    "quote": {"type": "string"},
                },
                "required": ["paragraph_id", "quote"],
            },
        },
    },
    "required": ["answer", "citations"],
}

_DISALLOWED_TOOLS = ",".join(
    [
        "run_terminal_cmd",
        "web_search",
        "web_fetch",
        "search_replace",
        "read_file",
        "grep",
        "list_dir",
        "write",
        "str_replace",
        "image_gen",
        "image_edit",
        "image_to_video",
        "reference_to_video",
    ]
)


class GrokProviderError(RuntimeError):
    pass


def parse_grok_output(stdout: str) -> tuple[dict[str, Any], str | None]:
    """Parse grok --output-format json (+ optional --json-schema) stdout."""
    raw = stdout.strip()
    if not raw:
        raise GrokProviderError("Grok 没有返回可用内容。")
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError:
        payload = _parse_answer_payload(raw)
        return payload, None
    if not isinstance(envelope, dict):
        raise GrokProviderError("Grok 返回格式无法识别，请重试。")
    if "answer" in envelope:
        payload = envelope
    else:
        payload = _parse_answer_payload(str(envelope.get("text") or ""))
    thread_id = envelope.get("sessionId") or envelope.get("session_id")
    return payload, str(thread_id) if thread_id else None


def _parse_answer_payload(text: str) -> dict[str, Any]:
    snippet = text.strip()
    if not snippet:
        raise GrokProviderError("Grok 返回了空回答。")
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", snippet, re.DOTALL)
    if fenced:
        snippet = fenced.group(1)
    try:
        payload = json.loads(snippet)
    except json.JSONDecodeError as exc:
        raise GrokProviderError("Grok 返回格式无法识别，请重试。") from exc
    if not isinstance(payload, dict) or "answer" not in payload:
        raise GrokProviderError("Grok 返回格式无法识别，请重试。")
    return payload


class GrokProvider:
    name = "grok"

    def __init__(self) -> None:
        self.settings = get_settings()
        self._semaphore = asyncio.Semaphore(max(1, self.settings.ai_max_concurrency))

    def executable(self) -> Path | None:
        configured = self.settings.grok_executable
        if configured:
            path = Path(configured)
            return path if path.exists() else None
        home_bin = self.settings.grok_home / "bin" / ("grok.exe" if os.name == "nt" else "grok")
        if home_bin.exists():
            return home_bin
        found = shutil.which("grok")
        return Path(found) if found else None

    async def status(self) -> dict[str, Any]:
        executable = self.executable()
        model = self.settings.grok_model
        if executable is None:
            return {
                "provider": self.name,
                "available": False,
                "authenticated": False,
                "model": model,
                "message": "未找到本机 Grok CLI，请确认已安装 Grok Build。",
            }
        auth_file = self.settings.grok_home / "auth.json"
        if not auth_file.exists():
            return {
                "provider": self.name,
                "available": False,
                "authenticated": False,
                "model": model,
                "message": "Grok 尚未登录，请先在本机执行 grok login。",
            }
        proxy = (self.settings.http_proxy or "").strip()
        message = "本地 Grok 已就绪。"
        if proxy:
            message = f"本地 Grok 已就绪（经代理 {proxy}）。"
        return {
            "provider": self.name,
            "available": True,
            "authenticated": True,
            "model": model,
            "message": message,
        }

    async def generate(self, prompt: str, *, thread_id: str | None = None) -> ProviderAnswer:
        executable = self.executable()
        if executable is None:
            raise GrokProviderError("未找到本机 Grok CLI，请确认已安装 Grok Build。")
        async with self._semaphore:
            try:
                return await self._run(executable, prompt, thread_id=thread_id)
            except GrokProviderError as exc:
                if thread_id and "resume" in str(exc).casefold():
                    return await self._run(executable, prompt, thread_id=None)
                raise

    async def _run(
        self,
        executable: Path,
        prompt: str,
        *,
        thread_id: str | None,
    ) -> ProviderAnswer:
        runtime = Path(self.settings.ai_runtime_dir) / "grok"
        runtime.mkdir(parents=True, exist_ok=True)
        prompt_path = runtime / f"prompt-{uuid4().hex}.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        args = [
            str(executable),
            "--prompt-file",
            str(prompt_path),
            "--json-schema",
            json.dumps(OUTPUT_SCHEMA, ensure_ascii=False),
            "--output-format",
            "json",
            "--max-turns",
            "1",
            "--no-subagents",
            "--disable-web-search",
            "--verbatim",
            "--permission-mode",
            "bypassPermissions",
            "--disallowed-tools",
            _DISALLOWED_TOOLS,
            "--cwd",
            str(runtime),
        ]
        if self.settings.grok_model:
            args.extend(["-m", self.settings.grok_model])
        if thread_id:
            args.extend(["--resume", thread_id])
        try:
            stdout = await self._communicate(args, runtime)
            payload, session_id = parse_grok_output(stdout)
            answer = str(payload.get("answer", "")).strip()
            if not answer:
                raise GrokProviderError("Grok 返回了空回答。")
            citations = [
                ProviderCitation(
                    paragraph_id=str(item.get("paragraph_id", "")),
                    quote=str(item.get("quote", "")).strip(),
                )
                for item in payload.get("citations", [])
                if isinstance(item, dict) and item.get("paragraph_id") and item.get("quote")
            ]
            return ProviderAnswer(
                answer=answer,
                citations=citations,
                thread_id=session_id or thread_id,
                model=self.settings.grok_model or "grok",
            )
        except TimeoutError as exc:
            raise GrokProviderError("本地 Grok 回答超时，请缩短问题后重试。") from exc
        except GrokProviderError:
            raise
        except Exception as exc:
            raise GrokProviderError(self._friendly_error(exc)) from exc
        finally:
            prompt_path.unlink(missing_ok=True)

    def _process_env(self) -> dict[str, str]:
        environment = os.environ.copy()
        # Keep executable/auth discovery and the CLI's actual home in sync.
        environment["GROK_HOME"] = str(self.settings.grok_home)
        proxy = (self.settings.http_proxy or "").strip()
        if proxy:
            for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
                environment[key] = proxy
            bypass = "127.0.0.1,localhost,::1"
            existing = environment.get("NO_PROXY") or environment.get("no_proxy") or ""
            environment["NO_PROXY"] = f"{existing},{bypass}" if existing else bypass
            environment["no_proxy"] = environment["NO_PROXY"]
        return environment

    async def _communicate(self, args: list[str], cwd: Path) -> str:
        environment = self._process_env()
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        process = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(cwd),
            env=environment,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            creationflags=creation_flags,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.settings.ai_timeout_seconds,
            )
        except TimeoutError:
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
            await process.communicate()
            raise
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace").strip()[-1200:]
            raise GrokProviderError(message or "Grok CLI 运行失败。")
        return stdout.decode("utf-8", errors="replace")

    @staticmethod
    def _friendly_error(exc: Exception) -> str:
        message = str(exc)
        lowered = message.casefold()
        if any(word in lowered for word in ("login", "auth", "unauthorized", "401")):
            return "Grok 尚未登录，请先在本机执行 grok login。"
        if "not found" in lowered or "找不到" in message:
            return "未找到本机 Grok CLI，请确认已安装 Grok Build。"
        return f"本地 Grok 暂不可用：{message or type(exc).__name__}"


_provider: GrokProvider | None = None


def get_grok_provider() -> GrokProvider:
    global _provider
    if _provider is None:
        _provider = GrokProvider()
    return _provider
