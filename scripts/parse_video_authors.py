"""解析 src/assets/video 目录下的视频文件名，提取作者信息。

作者识别规则（优先级从高到低）：
1. 文件名开头包含 【作者】 → 提取为作者
2. 文件名中间/末尾包含 【作者】（排除常见标签如竖屏、生日作等）→ 提取为作者
3. 文件名以 "作者-标题" 或 "作者~标题" 格式命名 → 提取分隔符之前的部分为作者
4. 无法识别作者 → 标记为 "未知"
"""

import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

VIDEO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "assets", "video")

# 【】中的常见标签关键词（非作者名）
TAG_KEYWORDS = ["竖屏", "横屏", "生日", "感谢", "投稿", "周年", "4K", "HD"]


def is_tag(text: str) -> bool:
    """判断【】中的内容是否为标签而非作者名。"""
    for keyword in TAG_KEYWORDS:
        if keyword in text:
            return True
    return False


def extract_author(filename: str) -> str:
    """从文件名中提取作者。"""
    name = os.path.splitext(filename)[0]

    # 规则1: 开头的【作者】
    bracket_match_start = re.match(r"【(.+?)】", name)
    if bracket_match_start:
        return bracket_match_start.group(1)

    # 规则2: 非开头的【作者】（排除标签）
    for m in re.finditer(r"【(.+?)】", name):
        content = m.group(1)
        if not is_tag(content):
            return content

    # 规则3: 以 "-" 或 "~" 分隔，取最先出现的分隔符之前的部分为作者
    dash_pos = name.find("-")
    tilde_pos = name.find("~")
    positions = []
    if dash_pos >= 0:
        positions.append(dash_pos)
    if tilde_pos >= 0:
        positions.append(tilde_pos)
    if positions:
        first_sep_pos = min(positions)
        author = name[:first_sep_pos].strip()
        if author:
            return author

    return "未知"


def main():
    if not os.path.isdir(VIDEO_DIR):
        print(f"目录不存在: {VIDEO_DIR}")
        return

    video_files = [f for f in os.listdir(VIDEO_DIR) if f.endswith((".mp4", ".webm", ".mkv", ".avi"))]
    video_files.sort()

    author_map = defaultdict(list)
    for filename in video_files:
        author = extract_author(filename)
        author_map[author].append(filename)

    # 按作者分组输出
    print(f"共找到 {len(video_files)} 个视频，识别出 {len(author_map)} 位作者\n")
    print("=" * 60)
    for author, files in sorted(author_map.items(), key=lambda x: -len(x[1])):
        print(f"\n【{author}】({len(files)} 个视频)")
        for f in files:
            print(f"  - {f}")

    # 汇总表
    print("\n" + "=" * 60)
    print(f"\n{'作者':<15} {'数量':>4}")
    print("-" * 22)
    for author, files in sorted(author_map.items(), key=lambda x: -len(x[1])):
        print(f"{author:<15} {len(files):>4}")
    print("-" * 22)
    print(f"{'合计':<15} {len(video_files):>4}")


if __name__ == "__main__":
    main()
