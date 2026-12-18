import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4

from PIL import Image, ImageOps

from services import image

OCR_LOCK = Lock()
MAX_OCR_EDGE = 4096
WINDOWS_LANGUAGE = {"ch": "zh-Hans-CN", "chinese_cht": "zh-Hant-TW", "japan": "ja-JP", "en": "en-US"}
CJK = r"\u3000-\u30ff\u3400-\u9fff\uff00-\uffef"


class OCRUnavailable(Exception):
    pass


class OCRBusy(Exception):
    pass


@lru_cache(maxsize=2)
def _engine(language: str):
    try:
        from paddle import inference  # Confirm that the optional inference runtime is installed.
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise OCRUnavailable("尚未安装本地 OCR。请在后端 Python 环境安装 PaddlePaddle 3.x 和 PaddleOCR 3.x。") from exc
    return PaddleOCR(
        lang=language,
        device="cpu",
        enable_mkldnn=False,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=True,
    )


def _ordered_blocks(result: dict, size: tuple[int, int], order: str) -> list[dict]:
    width, height = size
    lines = []
    for text, score, polygon in zip(result["rec_texts"], result["rec_scores"], result["rec_polys"]):
        text = text.strip()
        points = [[min(1, max(0, float(x) / width)), min(1, max(0, float(y) / height))] for x, y in polygon]
        if not text or len(points) < 3:
            continue
        left = min(x for x, _ in points)
        top = min(y for _, y in points)
        right = max(x for x, _ in points)
        bottom = max(y for _, y in points)
        lines.append((top, left, right, bottom - top, {
            "id": uuid4().hex,
            "text": text,
            "recognizedText": text,
            "confidence": float(score) if score is not None else None,
            "polygons": [points],
            "kind": "dialogue",
        }))

    # Sort regions sharing a row horizontally. The editor can correct ambiguous layouts.
    rows = []
    for line in sorted(lines, key=lambda line: line[0]):
        if not rows or line[0] - rows[-1][0][0] > min(line[3], rows[-1][0][3]) * 0.55:
            rows.append([])
        rows[-1].append(line)
    return [
        line[4]
        for row in rows
        for line in sorted(row, key=lambda line: -line[2] if order == "rtl" else line[1])
    ]


def _windows_result(oriented: Image.Image, language: str) -> dict:
    oriented.thumbnail((2560, 2560), Image.Resampling.LANCZOS)
    script = Path(__file__).with_name("comic_windows_ocr.ps1")
    with TemporaryDirectory(prefix="myhome-ocr-") as directory:
        input_path = Path(directory) / "page.png"
        oriented.convert("RGB").save(input_path)
        process = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
             str(input_path), WINDOWS_LANGUAGE[language]],
            capture_output=True, timeout=45, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    if process.returncode:
        raise RuntimeError(process.stderr.decode("utf-8", errors="replace"))
    result = json.loads(process.stdout)
    if result.get("languageMissing"):
        raise OCRUnavailable("Windows 缺少所选语言的 OCR。请安装对应语言的光学字符识别功能，或在后端安装 PaddleOCR。")
    texts, polygons = [], []
    for line in result["lines"]:
        left, top, right, bottom = line["box"]
        texts.append(re.sub(rf"(?<=[{CJK}]) +(?=[{CJK}])", "", line["text"]))
        polygons.append([(left, top), (right, top), (right, bottom), (left, bottom)])
    return {"rec_texts": texts, "rec_polys": polygons, "rec_scores": [None] * len(texts)}


def recognize(image_id: str, language: str, order: str) -> list[dict]:
    path, version = image.image_derivative_path(image_id, "file")
    if not OCR_LOCK.acquire(blocking=False):
        raise OCRBusy("另一张图片正在识别，请稍后重试")
    try:
        with Image.open(path) as original:
            oriented = ImageOps.exif_transpose(original)
        try:
            engine = _engine(language)
        except OCRUnavailable:
            if sys.platform != "win32":
                raise
            results = [_windows_result(oriented, language)]
        else:
            import numpy as np

            oriented.thumbnail((MAX_OCR_EDGE, MAX_OCR_EDGE), Image.Resampling.LANCZOS)
            pixels = np.ascontiguousarray(np.asarray(oriented.convert("RGB"))[:, :, ::-1])
            results = [
                result.json["res"]
                for result in engine.predict(
                    pixels, text_det_limit_side_len=MAX_OCR_EDGE, text_det_limit_type="max",
                )
            ]
        blocks = [block for result in results for block in _ordered_blocks(result, oriented.size, order)]
    finally:
        OCR_LOCK.release()
    if image.image_derivative_path(image_id, "file")[1] != version:
        raise OCRBusy("图片在识别期间发生变化，请重新识别")
    return [{**block, "sourceImageId": image_id, "sourceVersion": version} for block in blocks]
