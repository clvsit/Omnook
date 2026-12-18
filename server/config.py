"""全局路径与常量配置。"""

import json
import logging
import os

from pathlib import Path

# ========== 路径配置 ==========

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_CONFIG_FILE = PROJECT_ROOT / "model-config.json"


def _load_model_config() -> dict:
    """Read shared model locations without coupling them to either server."""
    if not MODEL_CONFIG_FILE.exists():
        return {}
    try:
        with MODEL_CONFIG_FILE.open("r", encoding="utf-8") as config_file:
            data = json.load(config_file)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"模型配置文件读取失败：{MODEL_CONFIG_FILE} ({exc})") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"模型配置文件格式错误：{MODEL_CONFIG_FILE}")
    return data


def _resolve_local_path(value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(os.path.expandvars(value)).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


MODEL_CONFIG = _load_model_config()
_MODELS_CONFIG = MODEL_CONFIG.get("models", {})
_ASR_MODEL_CONFIG = _MODELS_CONFIG.get("asr", {})
_TTS_MODEL_CONFIG = _MODELS_CONFIG.get("tts", {})

DATA_DIR = PROJECT_ROOT / "data"
VIDEO_DIR = DATA_DIR / "videos"
VIDEO_INFO_FILE = DATA_DIR / "videos.json"
IMAGE_DIR = DATA_DIR / "images"
IMAGE_INFO_FILE = DATA_DIR / "images.json"
AUDIO_DIR = DATA_DIR / "audios"
AUDIO_INFO_FILE = DATA_DIR / "audios.json"
VIDEO_QUIZ_DIR = DATA_DIR / "video-quiz-runs"
ARTICLE_DIR = DATA_DIR / "articles"
PROMPTS_FILE = DATA_DIR / "prompts.json"
PROMPT_IMAGES_DIR = DATA_DIR / "prompts"
PROMPT_COMPRESSED_IMAGES_DIR = DATA_DIR / "prompts-compressed"
PROMPT_THUMBNAILS_DIR = DATA_DIR / "prompts-thumbnails"
BOOKMARK_IMAGES_DIR = DATA_DIR / "bookmarks"
BOOKMARKS_FILE = DATA_DIR / "bookmarks.json"
NOVEL_DIR = DATA_DIR / "novels"
RSS_FEEDS_FILE = DATA_DIR / "rss_feeds.json"
RSS_CACHE_FILE = DATA_DIR / "rss_cache.json"
ASR_UPLOAD_DIR = DATA_DIR / "asr-uploads"
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL", str(_ASR_MODEL_CONFIG.get("name", "small")))
_LEGACY_WHISPER_MODEL_DIR = PROJECT_ROOT.parents[1] / "whisper_web" / "model_dir"
_DEFAULT_WHISPER_MODEL_DIR = (
    _LEGACY_WHISPER_MODEL_DIR
    if (_LEGACY_WHISPER_MODEL_DIR / f"{WHISPER_MODEL_SIZE}.pt").exists()
    else DATA_DIR / "whisper-models"
)
_ENV_WHISPER_MODEL_PATH = os.getenv("WHISPER_MODEL_PATH")
_ENV_WHISPER_MODEL_DIR = os.getenv("WHISPER_MODEL_DIR")
_CONFIGURED_WHISPER_MODEL_PATH = _resolve_local_path(
    _ENV_WHISPER_MODEL_PATH or _ASR_MODEL_CONFIG.get("path")
)
# Setting the legacy directory variable intentionally switches back to name + directory loading.
WHISPER_MODEL_PATH = None if _ENV_WHISPER_MODEL_DIR and not _ENV_WHISPER_MODEL_PATH else _CONFIGURED_WHISPER_MODEL_PATH
WHISPER_MODEL_DIR = Path(
    _ENV_WHISPER_MODEL_DIR
    or (str(WHISPER_MODEL_PATH.parent) if WHISPER_MODEL_PATH else str(_DEFAULT_WHISPER_MODEL_DIR))
)
WHISPER_MODEL_SOURCE = str(WHISPER_MODEL_PATH) if WHISPER_MODEL_PATH else WHISPER_MODEL_SIZE

TTS_MODEL_PATH = str(
    _resolve_local_path(os.getenv("TTS_MODEL_PATH") or _TTS_MODEL_CONFIG.get("path") or "D:/cache/models/qwen3tts")
)
TTS_FALLBACK_MODEL = os.getenv(
    "TTS_FALLBACK_MODEL", str(_TTS_MODEL_CONFIG.get("fallback", "Qwen/Qwen3-TTS"))
)

# ========== 文件扩展名 ==========

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".wmv", ".flv", ".mkv", ".webm"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".m4b", ".flac", ".aac", ".ogg", ".opus", ".wma", ".webm"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
ASR_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".flac",
    ".aac",
    ".ogg",
    ".opus",
    ".webm",
    ".mp4",
    ".mpg4",
    ".mpeg4",
    ".m4v",
}

def _video_upload_max_bytes() -> int:
    """Local video uploads default to 8 GiB. Illegal VIDEO_UPLOAD_MAX_FILE_GB falls back to 8."""
    raw = os.getenv("VIDEO_UPLOAD_MAX_FILE_GB", "").strip()
    if not raw:
        return 8 * 1024 * 1024 * 1024
    try:
        gigabytes = int(raw)
    except ValueError:
        gigabytes = 0
    if gigabytes < 1 or gigabytes > 32:
        logging.getLogger(__name__).warning("VIDEO_UPLOAD_MAX_FILE_GB=%s 无效，改用 8", raw)
        gigabytes = 8
    return gigabytes * 1024 * 1024 * 1024


VIDEO_UPLOAD_MAX_BYTES = _video_upload_max_bytes()

# ========== 其他常量 ==========

# 【】中的常见标签关键词（非作者名）
TAG_KEYWORDS = ["竖屏", "横屏", "生日", "感谢", "投稿", "周年", "4K", "HD"]

# ========== Whisper ASR ==========

WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")
WHISPER_CHUNK_SECONDS = max(5, int(os.getenv("WHISPER_CHUNK_SECONDS", "30")))
ASR_MAX_FILE_SIZE = max(1, int(os.getenv("ASR_MAX_FILE_MB", "500"))) * 1024 * 1024

# ========== RSS ==========

RSS_DEFAULT_REFRESH_MINUTES = max(15, int(os.getenv("RSS_DEFAULT_REFRESH_MINUTES", "30")))
RSS_REQUEST_TIMEOUT_SECONDS = max(3, int(os.getenv("RSS_REQUEST_TIMEOUT_SECONDS", "15")))
RSS_MAX_RESPONSE_SIZE = max(1, int(os.getenv("RSS_MAX_RESPONSE_MB", "5"))) * 1024 * 1024
RSS_MAX_ITEMS = max(100, int(os.getenv("RSS_MAX_ITEMS", "5000")))
RSS_AUTO_PAUSE_FAILURES = max(3, int(os.getenv("RSS_AUTO_PAUSE_FAILURES", "8")))
