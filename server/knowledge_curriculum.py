"""Read the project's review catalogues without starting the service."""
import json
from pathlib import Path

import grade6_review

KB_DIR = Path(__file__).resolve().parents[1] / "knowledge_base"
BOOKS = ("yuwen_g3s_unit1.json", "shuxue_rj_g3s_unit1.json", "yingyu_pep_g3s_unit1.json")


def _add_period(periods, seen_qids, lesson_id, period_no, qids):
    key = lesson_id, period_no
    qids = tuple(qids)
    if key in periods or seen_qids.intersection(qids) or len(qids) != len(set(qids)):
        raise ValueError(f"Duplicate period or question ID in {key}")
    seen_qids.update(qids)
    periods[key] = qids


def load_periods(kb_dir=KB_DIR):
    periods = {}
    seen_qids = set()
    full_books = ("shuxue_rj_g3s_full.json", "yingyu_pep_g3s_full.json")
    books = (*BOOKS, *(name for name in full_books if (kb_dir / name).is_file()))
    for book in books:
        unit = json.loads((kb_dir / book).read_text(encoding="utf-8"))["unit"]
        for lesson in unit["lessons"]:
            lesson_id = lesson.get("lesson_id") or lesson["id"]
            for period in lesson["periods"]:
                qids = (q.get("qid") or q["id"]
                        for module in period["modules"] for q in module["questions"])
                _add_period(periods, seen_qids, lesson_id, period["period_no"], qids)
    for book in grade6_review.BANKS:
        path = kb_dir / book
        if not path.is_file():
            continue
        unit = grade6_review.prepare_unit(json.loads(path.read_text(encoding="utf-8"))["unit"])
        for lesson in unit["lessons"]:
            lesson_id = lesson.get("lesson_id") or lesson["id"]
            for period in lesson["periods"]:
                qids = (q["qid"] for module in period["modules"] for q in module["questions"])
                _add_period(periods, seen_qids, lesson_id, period["period_no"], qids)
    return periods
