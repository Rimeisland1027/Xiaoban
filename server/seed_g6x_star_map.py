"""Seed every sixth-grade knowledge point onto one student with mixed mastery."""
import argparse
import json
import random
import time
from pathlib import Path

from knowledge_mastery import VERSION
from knowledge_store import connect, transaction

G6X = ("yw6x.%", "ma6x.%", "en6x.%")


def score_for(rng):
    # Spread across weak / consolidating / proficient / high.
    bucket = rng.random()
    if bucket < 0.22:
        return rng.randint(120_000, 480_000), "weak"
    if bucket < 0.55:
        return rng.randint(520_000, 740_000), "consolidating"
    if bucket < 0.82:
        return rng.randint(760_000, 890_000), "proficient"
    return rng.randint(910_000, 990_000), "high"


def seed(database, student_id, *, seed=20261207, replace=True):
    rng = random.Random(seed)
    now = int(time.time() * 1000)
    with connect(database) as db, transaction(db):
        student = db.execute(
            "SELECT student_id,display_name FROM kg_student WHERE student_id=? AND active=1",
            (student_id,),
        ).fetchone()
        if student is None:
            raise SystemExit(f"Student not found: {student_id}")
        points = db.execute(
            """SELECT kp_id FROM kg_point
               WHERE active=1 AND (kp_id LIKE ? OR kp_id LIKE ? OR kp_id LIKE ?)
               ORDER BY kp_id""",
            G6X,
        ).fetchall()
        if not points:
            raise SystemExit("No sixth-grade knowledge points published yet")
        if replace:
            db.execute(
                """DELETE FROM kg_user_knowledge
                   WHERE student_id=? AND (kp_id LIKE ? OR kp_id LIKE ? OR kp_id LIKE ?)""",
                (student_id, *G6X),
            )
        rows = []
        levels = {"weak": 0, "consolidating": 0, "proficient": 0, "high": 0}
        for (kp_id,) in points:
            score, level = score_for(rng)
            attempts = rng.randint(1, 6)
            if level == "weak":
                correct = rng.randint(0, max(0, attempts - 1))
            elif level == "high":
                correct = rng.randint(max(1, attempts - 1), attempts)
            else:
                correct = rng.randint(1, attempts)
            first = now - rng.randint(3, 40) * 86_400_000
            latest = first + rng.randint(0, now - first)
            last_correct = None if correct == 0 else latest - rng.randint(0, max(0, latest - first))
            if last_correct is not None and last_correct < first:
                last_correct = first
            rows.append((student_id, kp_id, score, attempts, correct, first, latest,
                         last_correct, VERSION))
            levels[level] += 1
        db.executemany(
            """INSERT INTO kg_user_knowledge
               (student_id,kp_id,mastery_score,attempt_count,correct_count,
                first_seen_at,last_reviewed_at,last_correct_at,scoring_version)
               VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(student_id,kp_id) DO UPDATE SET
                 mastery_score=excluded.mastery_score,
                 attempt_count=excluded.attempt_count,
                 correct_count=excluded.correct_count,
                 first_seen_at=excluded.first_seen_at,
                 last_reviewed_at=excluded.last_reviewed_at,
                 last_correct_at=excluded.last_correct_at,
                 scoring_version=excluded.scoring_version""",
            rows,
        )
    return {
        "student_id": student_id,
        "display_name": student[1],
        "points": len(rows),
        "by_level": levels,
        "seed": seed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("student_id")
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--keep-existing", action="store_true")
    args = parser.parse_args()
    print(json.dumps(seed(args.database, args.student_id, seed=args.seed,
                          replace=not args.keep_existing), ensure_ascii=False))
