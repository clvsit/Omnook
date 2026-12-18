"""Merge every completed video quiz into one catalog-visible master quiz."""

from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "video-quiz-runs"
MASTER_RUN_ID = "20260806_235959_999999"

# The player deliberately shows a random, unrelated clip while the user answers.
# Therefore the aggregate quiz must test remembered outfits, not details that can
# only be answered by looking at a numbered reference clip.
CLOTHING_TERMS = (
    "服装",
    "造型",
    "穿着",
    "穿",
    "上衣",
    "裙",
    "裤",
    "鞋",
    "袜",
    "袖",
    "束腰",
    "束身",
    "礼服",
    "配色",
    "衣袍",
    "轮廓",
    "搭配",
    "装饰",
    "开衩",
    "旗袍",
    "百褶",
    "领带",
    "领口",
)

NON_CLOTHING_QUESTION_TERMS = (
    "女团",
    "歌曲",
    "音乐",
    "舞蹈定格",
    "定格动作",
    "拍摄场景",
    "拍摄环境",
    "场景对应",
    "抽帧画面是在",
    "同时出现多人舞蹈",
)


def is_clothing_memory_question(question, clip_count):
    """Keep questions whose answer is mainly about a person's outfit."""
    prompt = str(question.get("question") or "")
    if any(term in prompt for term in NON_CLOTHING_QUESTION_TERMS):
        return False

    # Numbered clips are deliberately hidden in the challenge. A multi-video
    # question such as "片段 3 穿什么" therefore has no usable memory cue.
    if clip_count > 2 and "片段" in prompt:
        return False
    if question.get("options") and all(
        re.match(r"^片段\s*\d+$", str(option))
        for option in question["options"]
    ):
        return False

    searchable = " ".join(
        [
            prompt,
            *[str(option) for option in question.get("options", [])],
            str(question.get("explanation") or ""),
        ]
    )
    return any(term in searchable for term in CLOTHING_TERMS)


def memory_prompt(prompt, source_title):
    """Remove the implication that the hidden/replaying clip is the reference."""
    label = source_title or "对应视频"
    label = label.replace("服装与舞蹈观察", "服装造型")
    label = label.replace("服装、鞋子与舞蹈观察", "人物服装观察")
    replacements = (
        (r"^片段\s*1\s*中这套服装包含哪些明显元素？$", f"回忆「{label}」中的人物造型，以下哪些服装元素曾经出现？"),
        (r"^片段\s*2\s*中可以确认哪些服装细节？$", f"回忆「{label}」中的人物造型，以下哪些服装细节曾经出现？"),
        (r"^画面中的鞋袜搭配最符合哪项描述？$", f"回忆「{label}」中的人物造型，鞋袜搭配最符合哪项描述？"),
        (r"^比较两个片段，哪项总结正确？$", f"回忆「{label}」在不同画面中的服装造型，哪项总结正确？"),
    )
    for pattern, replacement in replacements:
        if re.match(pattern, prompt):
            return replacement

    numbered_clip = re.match(r"^片段\s*(\d+)\s*(?:中|的)(.+)$", prompt)
    if numbered_clip:
        remainder = numbered_clip.group(2).lstrip("，：: ")
        return f"回忆「{label}」中的人物造型，{remainder}"

    return prompt


def load_sources():
    sources = []
    for quiz_path in sorted(RUNS.glob("*/quiz.json")):
        data = json.loads(quiz_path.read_text(encoding="utf-8"))
        if data.get("status") != "completed" or data.get("isAggregate"):
            continue
        if not data.get("clips") or not data.get("questions"):
            continue
        sources.append((quiz_path.parent.name, data))
    return sources


def build_master():
    sources = load_sources()
    clips = []
    clip_id_by_path = {}
    questions = []

    for source_run_id, data in sources:
        source_id_map = {}
        for clip in data["clips"]:
            clip_path = str(clip["clipPath"])
            master_id = clip_id_by_path.get(clip_path)
            if master_id is None:
                master_id = len(clips) + 1
                merged_clip = copy.deepcopy(clip)
                merged_clip["id"] = master_id
                clips.append(merged_clip)
                clip_id_by_path[clip_path] = master_id
            source_id_map[int(clip["id"])] = master_id

        for original in data["questions"]:
            if not is_clothing_memory_question(original, len(data["clips"])):
                continue
            question = copy.deepcopy(original)
            question["id"] = len(questions) + 1
            question["category"] = "clothing_memory"
            question["questionMode"] = "memory"
            question["question"] = memory_prompt(
                str(question.get("question") or ""),
                data.get("title") or source_run_id,
            )
            question["sourceClipIds"] = sorted(
                {
                    source_id_map[source_id]
                    for source_id in question.get("sourceClipIds", [])
                    if source_id in source_id_map
                }
            )
            question["sourceQuizId"] = source_run_id
            question["sourceQuizTitle"] = data.get("title") or source_run_id
            questions.append(question)

    master_dir = RUNS / MASTER_RUN_ID
    master_dir.mkdir(parents=True, exist_ok=True)
    result = {
        "version": 1,
        "status": "completed",
        "isAggregate": True,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "seed": None,
        "model": "codex-visual-review+aggregate",
        "request": {
            "videoMatch": None,
            "videoName": None,
            "topic": "随机干扰播放下的人物服装记忆挑战",
            "requestedClips": len(clips),
            "framesPerClip": 2,
            "requestedQuestions": len(questions),
            "sourceQuizCount": len(sources),
        },
        "clips": clips,
        "title": "全部视频题库：人物服装记忆挑战",
        "questions": questions,
    }
    output = master_dir / "quiz.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"master={MASTER_RUN_ID} sources={len(sources)} clips={len(clips)} questions={len(questions)}")


if __name__ == "__main__":
    build_master()
