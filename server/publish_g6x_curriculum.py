"""Publish sixth-grade second-semester question→knowledge mappings for the star map."""
import argparse
import json
from pathlib import Path

import grade6_review
from knowledge_catalog import publish, validate
from knowledge_curriculum import KB_DIR, load_periods
from knowledge_store import connect

SUBJECT_BY_BANK = {
    "yuwen_g6x_v13.json": "chinese",
    "shuxue_g6x_v13.json": "math",
    "yingyu_g6x_v13.json": "english",
}
POINTS_BY_BANK = {
    "yuwen_g6x_v13.json": "yuwen_g6x_v13_points.json",
    "shuxue_g6x_v13.json": "shuxue_g6x_v13_points.json",
    "yingyu_g6x_v13.json": "yingyu_g6x_v13_points.json",
}
KIND_MAP = {
    "认读发音": "pronunciation",
    "概念": "concept",
    "理解应用": "application",
    "计算操作": "skill",
    "句型": "skill",
    "词汇": "fact",
    "语法": "skill",
    "阅读": "application",
    "语篇": "application",
    "交际": "skill",
    "语音": "pronunciation",
    "事实": "fact",
}


def stable_kp(raw_id):
    return raw_id.lower().replace("-", ".")


def load_point_index(kb_dir, bank_name, raw_bank):
    index = {}
    for point in raw_bank.get("knowledge_points", []):
        index[point["kp_id"]] = point
    companion = kb_dir / POINTS_BY_BANK[bank_name]
    if companion.is_file():
        for point in json.loads(companion.read_text(encoding="utf-8")).get("知识点", []):
            index.setdefault(point["kp_id"], point)
    return index


def category_for(subject, kind_zh, lesson_title, kp_name):
    title = lesson_title or ""
    name = kp_name or ""
    if subject == "chinese":
        if kind_zh == "认读发音":
            return "拼音"
        if "古诗" in title or "背诵" in name:
            return "阅读"
        if kind_zh == "理解应用":
            return "阅读"
        return "字词"
    if subject == "math":
        if any(word in title for word in ("圆柱", "圆锥", "圆", "图形")):
            return "图形"
        if kind_zh == "计算操作":
            return "计算"
        if kind_zh == "概念":
            return "概念"
        return "应用题"
    if kind_zh == "语音":
        return "拼音"
    if kind_zh in {"词汇", "句型", "语法", "阅读"}:
        return kind_zh
    if kind_zh in {"语篇"}:
        return "阅读"
    if "词" in name:
        return "词汇"
    return "表达"


def evidence_for(question):
    for key in ("criteria",):
        value = question.get(key)
        if isinstance(value, list) and value and isinstance(value[0], str) and value[0].strip():
            return value[0].strip()
    for key in ("explanation_child", "explanation", "correct_core", "source_note"):
        value = question.get(key)
        if isinstance(value, str) and value.strip() and not value.startswith("N/A"):
            return value.strip()
    return f"G6X v1.3 mapping for {question['qid']}"


def point_record(subject, lesson_title, raw_id, meta):
    kind_zh = (meta or {}).get("kind") or ""
    title = (meta or {}).get("name") or raw_id
    summary = (meta or {}).get("verify") or (meta or {}).get("rating_reason") or title
    if isinstance(summary, list):
        summary = "；".join(str(item) for item in summary if item)
    summary = str(summary).strip() or title
    return dict(
        kp_id=stable_kp(raw_id),
        title=title,
        subject=subject,
        category=category_for(subject, kind_zh, lesson_title, title),
        kind=KIND_MAP.get(kind_zh, "skill"),
        summary=summary[:240],
    )


def catalogues(kb_dir=KB_DIR):
    for bank_name, subject in SUBJECT_BY_BANK.items():
        path = kb_dir / bank_name
        raw = json.loads(path.read_text(encoding="utf-8"))
        points_index = load_point_index(kb_dir, bank_name, raw)
        unit = grade6_review.prepare_unit(raw["unit"])
        for lesson in unit["lessons"]:
            lesson_id = lesson.get("lesson_id") or lesson["id"]
            lesson_title = lesson.get("title") or lesson_id
            for period in lesson["periods"]:
                points, questions, seen = {}, [], set()
                for module in period["modules"]:
                    for question in module["questions"]:
                        raw_kp = question.get("kp_id")
                        if not raw_kp:
                            raise ValueError(f"Missing kp_id for {question['qid']}")
                        if raw_kp not in points:
                            points[raw_kp] = point_record(
                                subject, lesson_title, raw_kp, points_index.get(raw_kp))
                        if question["qid"] in seen:
                            raise ValueError(f"Duplicate question {question['qid']}")
                        seen.add(question["qid"])
                        questions.append(dict(
                            qid=question["qid"],
                            evidence=evidence_for(question),
                            points=[dict(kp_id=stable_kp(raw_kp), weight_bp=10000)],
                        ))
                yield dict(
                    schema_version=1,
                    mapping_version=f"{lesson_id.lower()}-p{period['period_no']}-v1",
                    lesson_id=lesson_id,
                    period_no=period["period_no"],
                    points=list(points.values()),
                    edges=[],
                    questions=questions,
                )


def publish_all(database, kb_dir=KB_DIR):
    periods = load_periods(kb_dir)
    releases = list(catalogues(kb_dir))
    for release in releases:
        validate(release, periods)
    published = 0
    with connect(database) as db:
        for release in releases:
            result = publish(db, release, periods)
            published += int(bool(result["published"]))
    return {
        "periods": len(releases),
        "questions": sum(len(item["questions"]) for item in releases),
        "points": len({point["kp_id"] for item in releases for point in item["points"]}),
        "published": published,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--kb-dir", type=Path, default=KB_DIR)
    args = parser.parse_args()
    print(json.dumps(publish_all(args.database, args.kb_dir), ensure_ascii=False))
