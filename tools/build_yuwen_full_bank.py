# -*- coding: utf-8 -*-
"""Convert the authored Chinese full-book bank into a runtime review bank.

The authored file is intentionally conservative and defaults every item to
disabled. This script creates a separate runtime bank without changing that
source file. Existing pilot banks stay enabled and this bank is additive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import OrderedDict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "knowledge_base/source/yuwen_g3s/question_bank.json"
DEFAULT_OUTPUT = ROOT / "knowledge_base/yuwen_g3s_full.json"
UNIT_NAMES = {
    1: "第一单元",
    2: "第二单元",
    3: "第三单元",
    4: "第四单元",
    5: "第五单元",
    6: "第六单元",
    7: "第七单元",
    8: "第八单元",
}
UNIT_COUNTS = {1: 46, 2: 55, 3: 66, 4: 43, 5: 21, 6: 67, 7: 42, 8: 67}
EXPECTED_QUESTIONS = 407
PINYIN_TOKEN = re.compile(r"[a-zü:āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]+[0-5]?", re.I)
ARTICLE = re.compile(r"^(\d+)(\*?)\s+(.+)$")


def spoken_text(question: dict) -> str:
    value = str(question["presentation"]["spoken_text"]).strip()
    if not value:
        raise ValueError(f"{question['qid']} has no spoken text")
    return value


def screen_text(question: dict) -> str:
    material = str(question.get("material", "")).strip()
    presentation = question["presentation"]
    prompt = str(presentation.get("display_prompt", question.get("prompt", ""))).strip()
    if question["task_type"] == "认读":
        return str(presentation.get("screen_text") or material or prompt).strip()
    return "\n".join(part for part in (material, prompt) if part)


def reading_items(question: dict) -> list[dict]:
    word = str(question.get("material") or question["presentation"].get("screen_text") or "").strip()
    targets = list(question.get("target_characters") or [])
    expected = str(question.get("expected_pinyin") or question.get("reference_answer") or "").strip()
    tokens = PINYIN_TOKEN.findall(expected)
    if not word or not targets:
        return []

    items = []
    for target in targets:
        if target not in word:
            raise ValueError(f"{question['qid']} target {target!r} is not in {word!r}")
        index = word.index(target)
        if len(tokens) == len(word):
            pinyin = tokens[index]
        elif len(tokens) == len(targets):
            pinyin = tokens[targets.index(target)]
        elif len(tokens) == 1:
            pinyin = tokens[0]
        else:
            raise ValueError(
                f"{question['qid']} cannot map {len(tokens)} pinyin tokens to {word!r}"
            )
        items.append({"word": word, "char": target, "pinyin": pinyin})
    return items


def runtime_question(question: dict) -> dict:
    strategy = question["rubric"]["strategy"]
    task_type = question["task_type"]
    is_recognition = task_type == "认读"
    evaluation_mode = {
        "semantic_rubric": "llm_semantic",
        "human_artifact": "manual_artifact",
        "audio_evidence": "reading" if is_recognition else "manual_audio",
    }[strategy]
    qtype = {
        "reading": "reading",
        "llm_semantic": "short_answer",
        "manual_artifact": "artifact",
        "manual_audio": "speech",
    }[evaluation_mode]
    items = reading_items(question) if is_recognition else []
    spoken = spoken_text(question)
    shown = screen_text(question)
    criteria = list(question["rubric"].get("criteria") or [])
    followup = str((question.get("followup") or {}).get("text") or "").strip()

    result = {
        "qid": question["qid"],
        "type": qtype,
        "stem": shown,
        "answer": str(question["reference_answer"]),
        "accept": [],
        "options": {},
        "explanation": str(question["reference_answer"]),
        "hint": followup or "请再想一想。",
        "difficulty": 1,
        "objective_id": question["objective_id"],
        "objective": question["objective"],
        "task_type": task_type,
        "unit_no": question["unit_no"],
        "textbook_location": question["textbook_location"],
        "material": question.get("material", ""),
        "prompt": question.get("prompt", ""),
        "screen_text": shown,
        "spoken_text": spoken,
        "response_mode": question.get("response_mode", "audio"),
        "evaluation_mode": evaluation_mode,
        "rubric_strategy": strategy,
        "criteria": criteria,
        "followup": followup,
        "source_schema": "xiaoban.authored_bank.v2",
        "coverage_role": question.get("coverage_role", ""),
        "evidence_objective_ids": list(question.get("evidence_objective_ids") or []),
    }
    if items:
        result["reading"] = items
    return result


def lesson_metadata(location: str, unit_no: int) -> tuple[int | None, str, str, str]:
    pages = ""
    match = re.search(r"（([^）]+)）\s*$", location)
    title = location[: match.start()].strip() if match else location.strip()
    if match:
        pages = match.group(1)
    article = ARTICLE.match(title)
    if article:
        lesson_no = int(article.group(1))
        title = article.group(3).strip()
        lesson_type = "略读课文" if article.group(2) else "精读课文"
        return lesson_no, title, pages, lesson_type
    if title.startswith("习作例文"):
        lesson_type = "习作例文"
    elif title.startswith("习作"):
        lesson_type = "习作"
    elif title.startswith("口语交际"):
        lesson_type = "口语交际"
    elif title == "语文园地":
        title = f"{UNIT_NAMES[unit_no]}·语文园地"
        lesson_type = "语文园地"
    elif title == "快乐读书吧 在那奇妙的王国里":
        lesson_type = "阅读"
    else:
        lesson_type = "栏目"
    return None, title, pages, lesson_type


def build(source: Path, output: Path) -> dict:
    authored = json.loads(source.read_text(encoding="utf-8"))
    if authored.get("schema_version") != "xiaoban.authored_bank.v2":
        raise ValueError("unsupported authored bank schema")
    raw_questions = authored.get("questions") or []
    if len(raw_questions) != EXPECTED_QUESTIONS:
        raise ValueError(
            f"expected {EXPECTED_QUESTIONS} authored questions, got {len(raw_questions)}"
        )
    if any(question["task_type"] == "书写" for question in raw_questions):
        raise ValueError("writing tasks must remain deferred from the spoken bank")

    qids = [question["qid"] for question in raw_questions]
    if len(qids) != len(set(qids)):
        raise ValueError("authored bank contains duplicate qids")

    runtime_questions = [runtime_question(question) for question in raw_questions]
    by_unit: dict[int, OrderedDict[str, list[dict]]] = {
        number: OrderedDict() for number in UNIT_NAMES
    }
    for question in runtime_questions:
        unit_no = int(question["unit_no"])
        if unit_no not in by_unit:
            raise ValueError(f"unexpected unit {unit_no} for {question['qid']}")
        location = str(question["textbook_location"]).strip()
        by_unit[unit_no].setdefault(location, []).append(question)

    actual_counts = {
        number: sum(len(items) for items in groups.values())
        for number, groups in by_unit.items()
    }
    if actual_counts != UNIT_COUNTS:
        raise ValueError(f"unit counts changed: {actual_counts}")

    lessons = []
    for unit_no, groups in by_unit.items():
        for location, questions in groups.items():
            lesson_id = f"YW3S-FULL-L{len(lessons) + 1:03d}"
            lesson_no, title, pages, lesson_type = lesson_metadata(location, unit_no)
            lessons.append(
                {
                    "lesson_id": lesson_id,
                    "lesson_no": lesson_no,
                    "title": title,
                    "lesson_type": lesson_type,
                    "unit_no": unit_no,
                    "textbook_pages": pages,
                    "aliases": [location, title, f"第{lesson_no}课" if lesson_no else ""],
                    "periods": [
                        {
                            "period_no": 1,
                            "period_id": lesson_id + "-P01",
                            "goal": f"复习“{title}”，按证据方式分项记录",
                            "modules": [
                                {
                                    "module_id": lesson_id + "-P01-M01",
                                    "name": location,
                                    "category": "课程复习",
                                    "textbook_pages": pages,
                                    "knowledge_points": [
                                        question["objective"] for question in questions
                                    ],
                                    "questions": questions,
                                }
                            ],
                        }
                    ],
                }
            )

    source_digest = hashlib.sha256(source.read_bytes()).hexdigest()
    bank = {
        "unit": {
            "subject": "语文",
            "grade": 3,
            "volume": "上册",
            "title": "三年级上册全册题库",
            "source_digest": source_digest,
            "lessons": lessons,
        }
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(
        json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(output)
    return {
        "output": str(output),
        "source_sha256": source_digest,
        "questions": len(raw_questions),
        "lessons": len(lessons),
        "by_unit": actual_counts,
        "recognition": sum(
            question["evaluation_mode"] == "reading" for question in runtime_questions
        ),
        "semantic": sum(
            question["rubric_strategy"] == "semantic_rubric"
            for question in runtime_questions
        ),
        "manual_artifact": sum(
            question["rubric_strategy"] == "human_artifact"
            for question in runtime_questions
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
