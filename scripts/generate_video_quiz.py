"""Randomly sample local videos and generate multiple-choice questions.

The script keeps short MP4 clips for review, extracts ordered JPEG frames for a
vision model, and calls an OpenAI-compatible ``/chat/completions`` endpoint.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_CONFIG_PATH = PROJECT_ROOT / "model-config.json"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".wmv", ".flv", ".mkv", ".webm", ".m4v"}


@dataclass
class ClipInfo:
    id: int
    sourceVideo: str
    sourcePath: str
    start: float
    end: float
    duration: float
    clipPath: str
    frames: list[str]


def load_model_settings() -> dict[str, Any]:
    if not MODEL_CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(MODEL_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"无法读取模型配置：{MODEL_CONFIG_PATH} ({exc})") from exc
    return data.get("models", {}).get("video_quiz", {})


def build_parser(settings: dict[str, Any]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从本地视频随机截取片段，并通过视觉大模型生成多选题。"
    )
    parser.add_argument("--video-dir", type=Path, default=PROJECT_ROOT / "data" / "videos")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "data" / "video-quiz-runs")
    parser.add_argument(
        "--resume-run",
        type=Path,
        default=None,
        help="复用已有 clips_ready 目录中的片段和代表帧，只继续生成题目。",
    )
    parser.add_argument("--clips", type=int, default=3, help="随机截取的片段数量，默认 3。")
    parser.add_argument("--clip-duration", type=float, default=12.0, help="每段长度（秒），默认 12。")
    parser.add_argument("--frames-per-clip", type=int, default=3, help="每段发送给模型的代表帧数量。")
    parser.add_argument("--questions", type=int, default=5, help="期望生成的题目数量。")
    parser.add_argument("--seed", type=int, default=None, help="指定随机种子以便复现。")
    parser.add_argument(
        "--video-match",
        default="",
        help="仅从文件名包含该文本的视频中抽样，例如：浮云上打个盹。",
    )
    parser.add_argument(
        "--video-name",
        default="",
        help="仅处理文件名完全一致的单个视频；用于播放器按需生成题目。",
    )
    parser.add_argument(
        "--topic",
        default="",
        help="指定题目关注方向，例如：服装、舞蹈动作。",
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("VIDEO_QUIZ_BASE_URL") or settings.get("baseUrl") or "https://api.openai.com/v1",
        help="OpenAI 兼容 API 根地址。",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("VIDEO_QUIZ_MODEL") or settings.get("model") or "",
        help="具备图片理解能力的模型名称。",
    )
    parser.add_argument(
        "--api-key-env",
        default=settings.get("apiKeyEnv") or "VIDEO_QUIZ_API_KEY",
        help="保存 API Key 的环境变量名称。",
    )
    parser.add_argument("--timeout", type=int, default=180, help="模型请求超时秒数。")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只生成片段、代表帧和清单，不调用大模型。",
    )
    return parser


def ensure_positive_args(args: argparse.Namespace) -> None:
    values = {
        "--clips": args.clips,
        "--clip-duration": args.clip_duration,
        "--frames-per-clip": args.frames_per_clip,
        "--questions": args.questions,
    }
    invalid = [name for name, value in values.items() if value <= 0]
    if invalid:
        raise ValueError(f"参数必须大于 0：{', '.join(invalid)}")


def require_media_tools() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing:
        raise RuntimeError(f"缺少媒体工具：{', '.join(missing)}，请安装并加入 PATH")


def run_command(command: list[str], action: str) -> None:
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "未知错误").strip()[-2000:]
        raise RuntimeError(f"{action}失败：{detail}")


def probe_duration(video_path: Path) -> float:
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    try:
        duration = float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError(f"无法读取视频时长：{video_path.name}") from exc
    if result.returncode != 0 or duration <= 0:
        raise RuntimeError(f"视频时长无效：{video_path.name}")
    return duration


def safe_stem(path: Path, max_length: int = 48) -> str:
    name = re.sub(r"[^\w\u3400-\u9fff-]+", "_", path.stem, flags=re.UNICODE).strip("_")
    return (name or "video")[:max_length]


def project_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def choose_start(
    duration: float,
    clip_duration: float,
    occupied: list[tuple[float, float]],
    rng: random.Random,
) -> float:
    max_start = max(0.0, duration - clip_duration)
    if max_start == 0:
        return 0.0
    padding = min(2.0, max_start / 4)
    low, high = padding, max(padding, max_start - padding)
    for _ in range(30):
        start = rng.uniform(low, high)
        end = start + clip_duration
        if all(end <= old_start or start >= old_end for old_start, old_end in occupied):
            return start
    return rng.uniform(0, max_start)


def create_clip(source: Path, destination: Path, start: float, duration: float) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        f"{start:.3f}",
        "-i",
        str(source),
        "-t",
        f"{duration:.3f}",
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(destination),
    ]
    run_command(command, f"截取片段 {destination.name}")


def extract_frames(clip_path: Path, output_dir: Path, duration: float, count: int) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for index in range(count):
        timestamp = duration * (index + 1) / (count + 1)
        frame_path = output_dir / f"frame_{index + 1:02d}.jpg"
        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{timestamp:.3f}",
            "-i",
            str(clip_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=1280:-2:force_original_aspect_ratio=decrease",
            "-q:v",
            "3",
            str(frame_path),
        ]
        run_command(command, f"提取代表帧 {frame_path.name}")
        frames.append(frame_path)
    return frames


def sample_clips(args: argparse.Namespace, run_dir: Path, rng: random.Random) -> list[ClipInfo]:
    video_dir = args.video_dir.resolve()
    if not video_dir.exists():
        raise FileNotFoundError(f"视频目录不存在：{video_dir}")
    videos = sorted(
        path for path in video_dir.iterdir() if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    )
    if args.video_match:
        keyword = args.video_match.casefold()
        videos = [path for path in videos if keyword in path.name.casefold()]
    if args.video_name:
        videos = [path for path in videos if path.name == args.video_name]
    if not videos:
        suffix = f"，文件名需包含：{args.video_match}" if args.video_match else ""
        raise FileNotFoundError(f"视频目录中没有符合条件的文件：{video_dir}{suffix}")

    rng.shuffle(videos)
    clips: list[ClipInfo] = []
    occupied_by_video: dict[Path, list[tuple[float, float]]] = {}
    attempts = 0
    max_attempts = max(len(videos) * 2, args.clips * 5)

    while len(clips) < args.clips and attempts < max_attempts:
        source = videos[attempts % len(videos)]
        attempts += 1
        try:
            source_duration = probe_duration(source)
        except RuntimeError as error:
            print(f"跳过：{error}", file=sys.stderr)
            continue

        actual_duration = min(args.clip_duration, source_duration)
        if actual_duration < 0.75:
            print(f"跳过过短视频：{source.name}", file=sys.stderr)
            continue
        occupied = occupied_by_video.setdefault(source, [])
        start = choose_start(source_duration, actual_duration, occupied, rng)
        end = min(source_duration, start + actual_duration)
        occupied.append((start, end))

        clip_id = len(clips) + 1
        clip_path = run_dir / "clips" / f"clip_{clip_id:02d}_{safe_stem(source)}.mp4"
        print(f"[{clip_id}/{args.clips}] {source.name}  {start:.1f}s - {end:.1f}s")
        create_clip(source, clip_path, start, end - start)
        frame_paths = extract_frames(
            clip_path,
            run_dir / "frames" / f"clip_{clip_id:02d}",
            end - start,
            args.frames_per_clip,
        )
        clips.append(
            ClipInfo(
                id=clip_id,
                sourceVideo=source.name,
                sourcePath=project_relative(source),
                start=round(start, 3),
                end=round(end, 3),
                duration=round(end - start, 3),
                clipPath=project_relative(clip_path),
                frames=[project_relative(frame) for frame in frame_paths],
            )
        )

    if len(clips) < args.clips:
        raise RuntimeError(f"仅成功生成 {len(clips)} 个片段，未达到要求的 {args.clips} 个")
    return clips


def image_data_url(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def load_existing_clips(run_dir: Path) -> tuple[int | None, list[ClipInfo]]:
    manifest_path = run_dir / "quiz.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"无法读取已有片段清单：{manifest_path}") from exc
    clips = []
    for item in data.get("clips", []):
        clip = ClipInfo(
            id=int(item["id"]),
            sourceVideo=str(item["sourceVideo"]),
            sourcePath=str(item["sourcePath"]),
            start=float(item["start"]),
            end=float(item["end"]),
            duration=float(item["duration"]),
            clipPath=str(item["clipPath"]),
            frames=[str(frame) for frame in item.get("frames", [])],
        )
        media_paths = [PROJECT_ROOT / clip.clipPath, *(PROJECT_ROOT / frame for frame in clip.frames)]
        if not clip.frames or any(not path.is_file() for path in media_paths):
            raise RuntimeError(f"已有片段文件不完整：片段 {clip.id}")
        clips.append(clip)
    if not clips:
        raise RuntimeError("已有清单中没有可复用的片段")
    return data.get("seed"), clips


def build_model_messages(
    clips: list[ClipInfo], question_count: int, topic: str = ""
) -> list[dict[str, Any]]:
    system_prompt = (
        "你是一名严谨的视频内容出题助手。服装、动作和场景题只能根据代表帧中清晰可见的信息出题，"
        "不得猜测人物身份、隐私或拍摄地点。音乐与女团常识题只能使用文件名中明确给出的歌曲、歌手或团体线索，"
        "线索不足时必须放弃该类题目，不可臆测。输出必须是合法 JSON。"
    )
    prompt = f"""
请根据下面 {len(clips)} 个随机视频片段的代表帧，生成 {question_count} 道中文多选题。
{f"优先围绕以下主题出题：{topic}。" if topic else ""}

要求：
1. 每题提供 4 个互不重复的选项，至少 1 个、最多 2 个正确答案。
2. correctAnswers 使用从 0 开始的选项索引数组，例如 [0, 2]。
3. 服装、舞蹈和场景问题必须能从画面直接判断；音乐或女团常识题必须能从明确的文件名线索判断。
4. 每题填写 sourceClipIds，指出依据的片段编号。
5. explanation 用一句话说明画面依据，不要包含时间戳之外的隐藏信息。
6. 尽量覆盖服装、鞋子、舞蹈动作与音乐；若文件名能可靠对应某个女团或其歌曲，可增加 1 至 2 道该女团的客观常识题。

严格返回以下结构，不要输出 Markdown：
{{
  "title": "视频观察挑战",
  "questions": [
    {{
      "question": "问题文本",
      "options": ["选项A", "选项B", "选项C", "选项D"],
      "correctAnswers": [0],
      "explanation": "判断依据",
      "sourceClipIds": [1]
    }}
  ]
}}
""".strip()

    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for clip in clips:
        content.append(
            {
                "type": "text",
                "text": (
                    f"片段 {clip.id}：{clip.sourceVideo}，"
                    f"原视频 {clip.start:.1f}s - {clip.end:.1f}s。以下图片按时间顺序排列。"
                ),
            }
        )
        for relative_frame in clip.frames:
            frame_path = PROJECT_ROOT / relative_frame
            content.append({"type": "image_url", "image_url": {"url": image_data_url(frame_path)}})

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": content},
    ]


def request_json(url: str, payload: dict[str, Any], api_key: str, timeout: int) -> dict[str, Any]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[-3000:]
        raise RuntimeError(f"模型接口返回 HTTP {exc.code}：{detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"无法连接模型接口：{exc.reason}") from exc


def extract_message_text(response: dict[str, Any]) -> str:
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("模型响应中缺少 choices[0].message.content") from exc
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) for part in content if isinstance(part, dict)
        )
    raise RuntimeError("模型返回了无法识别的内容格式")


def parse_model_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"模型没有返回合法 JSON：{exc}") from exc


def normalize_questions(data: dict[str, Any], requested_count: int, clip_count: int) -> dict[str, Any]:
    normalized = []
    for item in data.get("questions", []):
        if not isinstance(item, dict):
            continue
        options = [str(option).strip() for option in item.get("options", []) if str(option).strip()]
        answers = item.get("correctAnswers", item.get("correctAnswer", []))
        if isinstance(answers, int):
            answers = [answers]
        valid_answers = sorted({int(answer) for answer in answers if str(answer).isdigit() and int(answer) < len(options)})
        sources = item.get("sourceClipIds", [])
        if isinstance(sources, int):
            sources = [sources]
        valid_sources = sorted({int(source) for source in sources if str(source).isdigit() and 1 <= int(source) <= clip_count})
        question = str(item.get("question", "")).strip()
        if not question or len(options) != 4 or not valid_answers:
            continue
        normalized.append(
            {
                "id": len(normalized) + 1,
                "type": "multiple_choice",
                "question": question,
                "options": options,
                "correctAnswers": valid_answers[:2],
                "explanation": str(item.get("explanation", "")).strip(),
                "sourceClipIds": valid_sources,
            }
        )
        if len(normalized) >= requested_count:
            break
    if not normalized:
        raise RuntimeError("模型响应中没有可用的多选题")
    return {"title": str(data.get("title") or "视频观察挑战"), "questions": normalized}


def generate_questions(args: argparse.Namespace, clips: list[ClipInfo], run_dir: Path) -> dict[str, Any]:
    if not args.model:
        raise RuntimeError("未配置视觉模型，请在 model-config.json 填写 model 或使用 --model")
    endpoint = args.base_url.rstrip("/")
    if not endpoint.endswith("/chat/completions"):
        endpoint += "/chat/completions"
    api_key = os.getenv(args.api_key_env, "")
    payload = {
        "model": args.model,
        "messages": build_model_messages(clips, args.questions, args.topic),
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    try:
        response = request_json(endpoint, payload, api_key, args.timeout)
    except RuntimeError as error:
        # Some compatible servers understand multimodal messages but not response_format.
        if "HTTP 400" not in str(error):
            raise
        payload.pop("response_format", None)
        response = request_json(endpoint, payload, api_key, args.timeout)

    raw_text = extract_message_text(response)
    (run_dir / "model-response.txt").write_text(raw_text, encoding="utf-8")
    return normalize_questions(parse_model_json(raw_text), args.questions, len(clips))


def write_result(
    run_dir: Path,
    args: argparse.Namespace,
    seed: int,
    clips: list[ClipInfo],
    quiz: dict[str, Any] | None,
) -> Path:
    result = {
        "version": 1,
        "status": "clips_ready" if quiz is None else "completed",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "model": None if quiz is None else args.model,
        "request": {
            "videoMatch": args.video_match or None,
            "videoName": args.video_name or (
                clips[0].sourceVideo if len({clip.sourceVideo for clip in clips}) == 1 else None
            ),
            "topic": args.topic or None,
            "requestedClips": args.clips,
            "framesPerClip": args.frames_per_clip,
            "requestedQuestions": args.questions,
        },
        "clips": [asdict(clip) for clip in clips],
        "title": quiz.get("title") if quiz else "待生成的视频观察题",
        "questions": quiz.get("questions", []) if quiz else [],
    }
    output_path = run_dir / "quiz.json"
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    settings = load_model_settings()
    args = build_parser(settings).parse_args()
    ensure_positive_args(args)
    require_media_tools()

    if args.resume_run:
        run_dir = args.resume_run.resolve()
        existing_seed, clips = load_existing_clips(run_dir)
        seed = args.seed if args.seed is not None else existing_seed or random.SystemRandom().randrange(1, 2**31)
        print(f"复用已有片段：{run_dir}")
    else:
        seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1, 2**31)
        rng = random.Random(seed)
        run_name = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        run_dir = args.output_root.resolve() / run_name
        run_dir.mkdir(parents=True, exist_ok=False)
        print(f"随机种子：{seed}")
        print(f"输出目录：{run_dir}")
        clips = sample_clips(args, run_dir, rng)
    quiz = None if args.dry_run else generate_questions(args, clips, run_dir)
    output_path = write_result(run_dir, args, seed, clips, quiz)
    print(f"完成：{output_path}")
    if args.dry_run:
        print("当前为仅截取模式；配置视觉模型后去掉 --dry-run 即可生成题目。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"错误：{error}", file=sys.stderr)
        raise SystemExit(1)
