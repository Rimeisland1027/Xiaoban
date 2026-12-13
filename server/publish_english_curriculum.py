"""Publish the approved English objectives and question links, one release per period."""
import argparse
import json
from pathlib import Path

from knowledge_catalog import publish, validate
from knowledge_curriculum import KB_DIR, load_periods
from knowledge_store import connect


def catalogues():
    bank = json.loads((KB_DIR / "yingyu_pep_g3s_full.json").read_text(encoding="utf-8"))
    for lesson in bank["unit"]["lessons"]:
        for period in lesson["periods"]:
            points, questions = [], []
            for module in period["modules"]:
                point = "en.g3s." + module["module_id"].removeprefix("EN3S-").lower().replace("-", ".")
                title = module["name"]
                if any(word in title for word in ("字母", "音", "词")):
                    category = "字词"
                elif any(word in title for word in ("故事", "阅读")):
                    category = "阅读"
                else:
                    category = "表达"
                points.append(dict(kp_id=point, title=title, subject="english", category=category,
                                   kind="skill", summary=f"{lesson['title']} · {title}"))
                for q in module["questions"]:
                    questions.append(dict(qid=q["qid"], evidence=q["criteria"][0],
                                          points=[dict(kp_id=point, weight_bp=10000)]))
            yield dict(schema_version=1, mapping_version=period["period_id"].lower() + "-v1",
                       lesson_id=lesson["lesson_id"], period_no=period["period_no"],
                       points=points, edges=[], questions=questions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    periods = load_periods()
    releases = list(catalogues())
    for release in releases:
        validate(release, periods)
    with connect(args.database) as db:
        for release in releases:
            publish(db, release, periods)
