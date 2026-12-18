"""Whisper ASR service with lazy model loading and bounded-memory streaming."""

from __future__ import annotations

import importlib.util
import gc
import logging
import queue
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Iterator

from config import (
    WHISPER_CHUNK_SECONDS,
    WHISPER_DEVICE,
    WHISPER_MODEL_DIR,
    WHISPER_MODEL_PATH,
    WHISPER_MODEL_SIZE,
    WHISPER_MODEL_SOURCE,
)

logger = logging.getLogger(__name__)

_PUNCTUATION_RE = re.compile(r"[，。！？；：、,.!?;:]")


class WhisperModelManager:
    """Owns a single lazily-loaded Whisper model and serializes inference."""

    def __init__(self) -> None:
        self._model = None
        self._whisper = None
        self._device = None
        self._state = "unloaded"
        self._last_error = None
        self._load_lock = threading.Lock()
        self.inference_lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def device(self) -> str | None:
        return self._device

    @property
    def state(self) -> str:
        return self._state

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def get_model(self):
        if self._model is not None:
            return self._model, self._whisper, self._device

        with self._load_lock:
            if self._model is not None:
                return self._model, self._whisper, self._device

            try:
                import torch
                import whisper
            except ImportError as exc:
                self._state = "error"
                self._last_error = "缺少 Whisper 运行依赖"
                raise RuntimeError(
                    "缺少 Whisper 运行依赖，请执行 pip install -r server/requirements.txt"
                ) from exc

            device = WHISPER_DEVICE
            if device == "auto":
                device = "cuda" if torch.cuda.is_available() else "cpu"

            WHISPER_MODEL_DIR.mkdir(parents=True, exist_ok=True)
            logger.info(
                "Loading Whisper model source=%s device=%s model_dir=%s",
                WHISPER_MODEL_SOURCE,
                device,
                WHISPER_MODEL_DIR,
            )
            self._state = "loading"
            self._last_error = None
            try:
                model = whisper.load_model(
                    WHISPER_MODEL_SOURCE,
                    device=device,
                    download_root=str(WHISPER_MODEL_DIR),
                )
            except Exception as exc:
                self._state = "error"
                self._last_error = str(exc)
                raise RuntimeError(f"Whisper 模型加载失败：{exc}") from exc

            self._model = model
            self._whisper = whisper
            self._device = device
            self._state = "loaded"
            return self._model, self._whisper, self._device

    def transcribe(self, audio_chunk, **kwargs):
        """Run one inference while preventing concurrent unload."""
        with self.inference_lock:
            if self._model is None:
                raise RuntimeError("Whisper 模型已释放，请重新进入音频转写工具")
            return self._model.transcribe(audio_chunk, **kwargs)

    def unload(self) -> bool:
        """Drop the model and ask PyTorch to return unused CUDA memory."""
        with self.inference_lock:
            with self._load_lock:
                if self._model is None:
                    self._state = "unloaded"
                    self._device = None
                    return False

                self._state = "unloading"
                model = self._model
                self._model = None
                self._whisper = None
                self._device = None
                del model
                gc.collect()

                try:
                    import torch
                except ImportError:
                    torch = None

                if torch is not None:
                    try:
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                            if hasattr(torch.cuda, "ipc_collect"):
                                torch.cuda.ipc_collect()
                    except RuntimeError:
                        logger.warning("Unable to fully clear the CUDA cache", exc_info=True)

                self._state = "unloaded"
                self._last_error = None
                return True


model_manager = WhisperModelManager()


def dependency_status() -> dict:
    return {
        "whisperInstalled": importlib.util.find_spec("whisper") is not None,
        "ffmpegInstalled": shutil.which("ffmpeg") is not None,
        "modelLoaded": model_manager.is_loaded,
        "modelState": model_manager.state,
        "lastError": model_manager.last_error,
        "model": WHISPER_MODEL_SIZE,
        "modelPath": str(WHISPER_MODEL_PATH) if WHISPER_MODEL_PATH else None,
        "modelDir": str(WHISPER_MODEL_DIR),
        "device": model_manager.device or WHISPER_DEVICE,
        "chunkSeconds": WHISPER_CHUNK_SECONDS,
    }


class TranscriptionJob:
    """Background transcription job consumed by an SSE response."""

    def __init__(
        self,
        audio_path: Path,
        *,
        language: str | None,
        punctuation: bool,
        normalize_numbers: bool,
    ) -> None:
        self.audio_path = audio_path
        self.language = _normalize_language(language)
        self.punctuation = punctuation
        self.normalize_numbers = normalize_numbers
        self.events: queue.Queue[dict] = queue.Queue(maxsize=64)
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, name="whisper-asr", daemon=True)

    def start(self) -> "TranscriptionJob":
        self._thread.start()
        return self

    def cancel(self) -> None:
        self._stop_event.set()

    def get(self, timeout: float | None = None) -> dict:
        return self.events.get(timeout=timeout)

    def _put(self, event: dict) -> bool:
        while not self._stop_event.is_set():
            try:
                self.events.put(event, timeout=0.5)
                return True
            except queue.Full:
                continue
        return False

    def _run(self) -> None:
        try:
            self._put({"type": "status", "status": "loading_model", "message": "正在加载 Whisper 模型"})
            _model, _whisper, device = model_manager.get_model()
            self._put(
                {
                    "type": "status",
                    "status": "transcribing",
                    "message": "正在识别音频",
                    "model": WHISPER_MODEL_SIZE,
                    "device": device,
                }
            )

            duration = _probe_duration(self.audio_path)
            full_text_parts: list[str] = []
            segment_count = 0

            for audio_chunk, time_offset in _decode_audio_chunks(
                self.audio_path, WHISPER_CHUNK_SECONDS, self._stop_event
            ):
                if self._stop_event.is_set():
                    return

                if self._stop_event.is_set():
                    return
                result = model_manager.transcribe(
                    audio_chunk,
                    language=self.language,
                    task="transcribe",
                    fp16=device == "cuda",
                    verbose=False,
                    condition_on_previous_text=False,
                )

                for segment in result.get("segments", []):
                    text = _format_text(str(segment.get("text", "")), self.punctuation)
                    if not text:
                        continue
                    if not full_text_parts:
                        text = text.lstrip()
                    full_text_parts.append(text)
                    segment_count += 1
                    start = round(float(segment.get("start", 0)) + time_offset, 2)
                    end = round(float(segment.get("end", 0)) + time_offset, 2)
                    progress = min(100.0, end / duration * 100) if duration else None
                    if not self._put(
                        {
                            "type": "segment",
                            "delta": text,
                            "segment": {"start": start, "end": end, "text": text},
                            "progress": round(progress, 1) if progress is not None else None,
                        }
                    ):
                        return

            full_text = "".join(full_text_parts)
            self._put(
                {
                    "type": "done",
                    "text": full_text,
                    "segments": segment_count,
                    "duration": round(duration, 2) if duration else None,
                    "normalizeNumbers": self.normalize_numbers,
                }
            )
        except Exception as exc:
            logger.exception("Whisper transcription failed")
            self._put({"type": "error", "error": str(exc)})
        finally:
            try:
                self.audio_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Unable to delete temporary ASR file: %s", self.audio_path)


def start_transcription(
    audio_path: Path,
    *,
    language: str | None = "zh",
    punctuation: bool = True,
    normalize_numbers: bool = True,
) -> TranscriptionJob:
    return TranscriptionJob(
        audio_path,
        language=language,
        punctuation=punctuation,
        normalize_numbers=normalize_numbers,
    ).start()


def _normalize_language(language: str | None) -> str | None:
    if not language:
        return None
    value = language.strip().lower()
    if value in {"auto", "automatic", "detect"}:
        return None
    if value.startswith("zh"):
        return "zh"
    return value.split("-")[0]


def _format_text(text: str, punctuation: bool) -> str:
    return text if punctuation else _PUNCTUATION_RE.sub("", text)


def _probe_duration(audio_path: Path) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        return float(result.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _decode_audio_chunks(
    audio_path: Path,
    chunk_seconds: int,
    stop_event: threading.Event,
) -> Iterator[tuple[object, float]]:
    """Decode PCM from ffmpeg incrementally so long files do not fill RAM."""
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("缺少 numpy，无法解码音频") from exc

    if not shutil.which("ffmpeg"):
        raise RuntimeError("未找到 ffmpeg，请安装后将 ffmpeg 加入系统 PATH")

    sample_rate = 16000
    bytes_per_sample = 4
    chunk_bytes = chunk_seconds * sample_rate * bytes_per_sample
    command = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-i",
        str(audio_path),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "pipe:1",
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sample_offset = 0

    try:
        while not stop_event.is_set():
            raw = _read_up_to(process.stdout, chunk_bytes, stop_event)
            if not raw:
                break
            usable_length = len(raw) - (len(raw) % bytes_per_sample)
            if usable_length <= 0:
                break
            audio = np.frombuffer(raw[:usable_length], dtype=np.float32).copy()
            yield audio, sample_offset / sample_rate
            sample_offset += len(audio)
            if len(raw) < chunk_bytes:
                break

        if stop_event.is_set():
            return
        return_code = process.wait(timeout=10)
        if return_code != 0:
            error_text = process.stderr.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"ffmpeg 音频解码失败：{error_text[-800:] or '未知错误'}")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
        if process.stdout:
            process.stdout.close()
        if process.stderr:
            process.stderr.close()


def _read_up_to(stream, target_bytes: int, stop_event: threading.Event) -> bytes:
    chunks = bytearray()
    while len(chunks) < target_bytes and not stop_event.is_set():
        part = stream.read(target_bytes - len(chunks))
        if not part:
            break
        chunks.extend(part)
    return bytes(chunks)
