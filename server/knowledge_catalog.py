"""Validate and publish one reviewed lesson period's knowledge catalogue."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from knowledge_curriculum import KB_DIR, load_periods
from knowledge_store import connect, migrate, publish_mapping, transaction

PILOT = KB_DIR / "knowledge_pilot_yuwen_l01_p1.json"
SUBJECTS = {"chinese": "YW", "math": "MA", "english": "EN"}
CATEGORIES = {
    "拼音", "字词", "阅读", "表达", "钟面", "时间单位", "单位换算", "经过时间",
    "计算", "图形", "应用题", "概念", "词汇", "句型", "语法",
}
KINDS = {"concept", "fact", "pronunciation", "skill", "application"}
RELATIONS = {"prerequisite", "part_of", "related"}
POINT_FIELDS = ("kp_id", "title", "subject", "category", "kind", "summary")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lesson_matches_subject(subject, lesson_id):
    prefix = SUBJECTS.get(subject)
    if not prefix:
        return False
    head = lesson_id.split("-", 1)[0]
    if head == prefix:
        return True
    if subject == "chinese" and lesson_id.startswith("YW6X-FULL-"):
        return True
    if subject == "math" and lesson_id.startswith("MATH6X-"):
        return True
    if subject == "english" and (
            lesson_id.startswith("EN3S-FULL-") or lesson_id.startswith("EN6X-FULL-")):
        return True
    return False


def validate(catalog, periods):
    require(catalog["schema_version"] == 1, "Unsupported catalogue format")
    version, lesson_id, period_no = (catalog[key] for key in ("mapping_version", "lesson_id", "period_no"))
    require(isinstance(version, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*", version),
            "Invalid mapping version")
    scope = set(periods.get((lesson_id, period_no), ()))
    require(bool(scope), "Unknown or empty lesson period")
    points = {}
    for point in catalog["points"]:
        row = tuple(point[k] for k in POINT_FIELDS)
        kp_id, title, subject, category, kind, summary = row
        require(isinstance(kp_id, str) and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", kp_id)
                and kp_id not in points, f"Invalid or duplicate point ID: {kp_id}")
        require(all(isinstance(value, str) and value.strip() for value in (title, summary))
                and category in CATEGORIES and kind in KINDS
                and lesson_matches_subject(subject, lesson_id),
                f"Invalid point metadata: {kp_id}")
        points[kp_id] = (*row, f"{lesson_id}-P{period_no}")
    edges = set()
    for edge in catalog["edges"]:
        source, target, relation = (edge[key] for key in ("source", "target", "relation"))
        value = source, target, relation
        require(source in points and target in points and source != target and relation in RELATIONS
                and (relation != "related" or source < target) and value not in edges,
                f"Invalid or duplicate edge: {value}")
        edges.add(value)
    seen = set()
    mappings = []
    for question in catalog["questions"]:
        qid = question["qid"]
        require(qid in scope and qid not in seen, f"Unknown or duplicate question ID: {qid}")
        seen.add(qid)
        require(isinstance(question["evidence"], str) and question["evidence"].strip(),
                f"Missing content review note: {qid}")
        links = {}
        for link in question["points"]:
            kp_id, weight = link["kp_id"], link["weight_bp"]
            require(kp_id in points and kp_id not in links and type(weight) is int and 1 <= weight <= 10000,
                    f"Invalid point or weight for {qid}: {kp_id}")
            links[kp_id] = weight
        require(sum(links.values()) == 10000, f"Weights must total 10000 for {qid}")
        mappings.extend((qid, kp_id, weight) for kp_id, weight in links.items())
    require(seen == scope, f"Unmapped questions: {', '.join(sorted(scope - seen))}")
    require(set(points) == {kp_id for _, kp_id, _ in mappings}, "Catalogue contains unused points")
    return version, points, sorted(edges), mappings, scope


def publish(db, catalog, periods):
    version, points, edges, mappings, scope = validate(catalog, periods)
    digest = sha256(json.dumps(catalog, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    with transaction(db):
        release = db.execute("SELECT checksum FROM kg_catalog_release WHERE version=?",
                             (version,)).fetchone()
        require(release is None or release == (digest,), "Published catalogue version has different content")
        for kp_id, row in points.items():
            existing = db.execute("""SELECT kp_id,title,subject,category,kind,summary,curriculum_ref
                                     FROM kg_point WHERE kp_id=?""", (kp_id,)).fetchone()
            require(existing is None or existing == row, f"Existing point has different content: {kp_id}")
            if existing is None:
                db.execute("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary,curriculum_ref)
                              VALUES (?,?,?,?,?,?,?)""", row)
        db.executemany("""INSERT INTO kg_edge VALUES (?,?,?)
                          ON CONFLICT(source,target,relation) DO NOTHING""", edges)
        changed = publish_mapping(db, version, mappings, scope)
        if release is None:
            db.execute("INSERT INTO kg_catalog_release VALUES (?,?)", (version, digest))
    return {"version": version, "points": len(points), "edges": len(edges),
            "questions": len(scope), "mappings": len(mappings), "published": changed or release is None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=PILOT)
    parser.add_argument("--database", type=Path,
                        help="Publish to this migrated test database. Omit to validate in a disposable database.")
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    periods = load_periods()
    if args.database:
        with connect(args.database) as db:
            result = publish(db, catalog, periods)
    else:
        with TemporaryDirectory() as temp:
            path = Path(temp) / "validation.db"
            path.touch()
            migrate(path)
            with connect(path) as db:
                result = publish(db, catalog, periods)
            result["published"] = False
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
