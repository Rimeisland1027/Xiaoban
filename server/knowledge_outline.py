"""Serve the reviewed knowledge outline and publish its relations to the graph store.

The outline file is built by build_g6x_outline.py. It carries the teaching structure
(学科 → 单元 → 小节或课文 → 知识点) and the relations between points (先修、相关).

用法: python server/knowledge_outline.py publish <knowledge.db>   # 把关系写进 kg_edge
"""
import argparse
import json
from pathlib import Path

from knowledge_store import connect, transaction

OUTLINE = Path(__file__).resolve().parents[1] / "knowledge_base" / "g6x_knowledge_outline.json"
_cache = {}


def load(path=OUTLINE):
    """Return the outline, re-reading it only when the file changes. None if it is absent."""
    path = Path(path)
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        return None
    cached = _cache.get(path)
    if cached is None or cached[0] != stamp:
        cached = _cache[path] = stamp, json.loads(path.read_text(encoding="utf-8"))
    return cached[1]


def publish_relations(db, outline):
    """Insert outline relations whose two points are both in the catalogue. Idempotent."""
    known = {row[0] for row in db.execute("SELECT kp_id FROM kg_point WHERE active=1")}
    rows = [(r["source"], r["target"], r["relation"]) for r in outline["relations"]
            if r["source"] in known and r["target"] in known]
    with transaction(db):
        before = db.execute("SELECT count(*) FROM kg_edge").fetchone()[0]
        db.executemany("""INSERT INTO kg_edge VALUES (?,?,?)
                          ON CONFLICT(source,target,relation) DO NOTHING""", rows)
        after = db.execute("SELECT count(*) FROM kg_edge").fetchone()[0]
    return dict(relations=len(outline["relations"]), matched=len(rows),
                skipped=len(outline["relations"]) - len(rows), inserted=after - before, edges=after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("publish").add_argument("database", type=Path)
    args = parser.parse_args()
    outline = load()
    if outline is None:
        raise SystemExit(f"Outline not found: {OUTLINE}")
    with connect(args.database) as db:
        print(json.dumps(publish_relations(db, outline), ensure_ascii=False))


if __name__ == "__main__":
    main()
