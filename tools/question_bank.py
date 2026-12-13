# -*- coding: utf-8 -*-
"""Shared question-bank loading and TTS text preparation for cached audio (voice spec v2)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

# 语音生成规范 v2：统一 mode=zh / inference_zero_shot。
# 纯中文用原普通话参考，英语题与中英混读用已试听确认的混合参考，各自独立缓存版本。
ZH_VERSION = "xiaoban-rl-zh-unified-v1"
BILINGUAL_VERSION = "xiaoban-rl-zh-bilingual-ref-v1"
EN_VERSION = BILINGUAL_VERSION  # 兼容旧脚本；v2 起英语题也用混合参考版本

SPEAKER_ZH = "xiaoban_v1"
SPEAKER_BILINGUAL = "xiaoban_bilingual_v1"

GAP_SECONDS = 0.0  # v2 不分段，无段间补静音

ASCII_LETTERS = re.compile(r"[A-Za-z]")
CJK = re.compile(r"[\u3400-\u9fff]")
WORD_PARTS = re.compile(r"([A-Za-z]+(?:[ ’'\-]+[A-Za-z]+)*)")

# 规范第 5 节：中文句子里以字母形式出现的人名先改写为汉字；
# 引号内的英文句子、短语、单词保留原拼写。
NAME_MAP = {"Chen Jie": "陈洁", "Mike": "迈克", "Sarah": "萨拉", "John": "约翰"}
NAME_PATTERN = re.compile(r"\b(?:Chen Jie|Mike|Sarah|John)\b")
_OPEN_QUOTES = "“‘" + chr(34)
_CLOSE_QUOTES = "”’" + chr(34)


def map_names_outside_quotes(text: str) -> str:
    """Apply the Chinese-context name mapping only outside quoted English."""
    pieces = []
    buffer = []
    in_quote = False
    for char in text:
        if not in_quote and char in _OPEN_QUOTES:
            pieces.append(_map_names("".join(buffer)))
            buffer = [char]
            in_quote = True
        elif in_quote:
            buffer.append(char)
            if char in _CLOSE_QUOTES:
                pieces.append("".join(buffer))
                buffer = []
                in_quote = False
        else:
            buffer.append(char)
    tail = "".join(buffer)
    pieces.append(tail if in_quote else _map_names(tail))
    return "".join(pieces)


def _map_names(segment: str) -> str:
    return NAME_PATTERN.sub(lambda match: NAME_MAP[match.group(0)], segment)


def synthesis_text(text: str) -> str:
    text = re.sub(r"\s*\n+\s*", "，", text)
    text = re.sub(r"[ \t]+", " ", text).strip()
    text = re.sub(r"，{2,}", "，", text)
    return map_names_outside_quotes(text)


def is_bilingual(text: str) -> bool:
    return bool(ASCII_LETTERS.search(text))


def speaker_for(text: str) -> str:
    return SPEAKER_BILINGUAL if is_bilingual(text) else SPEAKER_ZH


def version_for(text: str) -> str:
    return BILINGUAL_VERSION if is_bilingual(text) else ZH_VERSION


def cache_key(version: str, text: str) -> str:
    return hashlib.sha256((version + "\0" + text).encode("utf-8")).hexdigest()


def _walk_questions(unit: dict):
    for lesson in unit.get("lessons") or []:
        for period in lesson.get("periods") or []:
            for module in period.get("modules") or []:
                for question in module.get("questions") or []:
                    yield question


def _record(qid, subject, kind, stem, text):
    text = str(text or "").strip()
    if not qid:
        raise ValueError("question without qid")
    if not text:
        raise ValueError(f"{qid} has empty spoken text")
    spoken = synthesis_text(text)
    return {
        "qid": str(qid),
        "subject": subject,
        "type": str(kind or ""),
        "stem": str(stem or ""),
        "spoken_text": text,
        "version": version_for(spoken),
        "speaker": speaker_for(spoken),
    }


def load_questions(path) -> list:
    """Load a flat authored bank or a nested unit/lesson/period/module bank."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    flat = data.get("questions")
    if isinstance(flat, list) and flat:
        rows = []
        for question in flat:
            presentation = question.get("presentation") or {}
            rows.append(
                _record(
                    question.get("qid"),
                    question.get("subject", "语文"),
                    question.get("task_type") or question.get("type"),
                    question.get("prompt") or question.get("stem"),
                    presentation.get("spoken_text") or question.get("spoken_text"),
                )
            )
        return rows
    unit = data.get("unit") or {}
    subject = unit.get("subject", "")
    rows = [
        _record(
            question.get("qid") or question.get("id"),
            subject,
            question.get("type"),
            question.get("stem"),
            question.get("spoken_text") or question.get("stem"),
        )
        for question in _walk_questions(unit)
    ]
    if not rows:
        raise ValueError(f"no questions in {path}")
    return rows


def segment_text(text: str) -> list:
    """Legacy helper: split mixed text into single-language segments (v1 only)."""
    segments = []
    for part in WORD_PARTS.split(text):
        part = part.strip().lstrip(" \t\u3000，。！？、；：,.!?;:…—–·-")
        if not part:
            continue
        english = bool(ASCII_LETTERS.search(part)) and not CJK.search(part)
        if not english and not CJK.search(part):
            continue
        segments.append({"text": part, "mode": "en" if english else "zh"})
    if not segments:
        raise ValueError(f"no speakable text in {text!r}")
    return segments
