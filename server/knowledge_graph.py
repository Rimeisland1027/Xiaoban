"""Read a student's evaluated knowledge inside the caller's authorized snapshot."""
import json
from copy import deepcopy
from collections import Counter
from datetime import datetime, timezone

from knowledge_mastery import mastery_status
import knowledge_outline
import curriculum_book

SUBJECTS = {"chinese": "语文", "math": "数学", "english": "英语"}
KINDS = {"concept", "fact", "pronunciation", "skill", "application"}
LEVELS = {"weak", "consolidating", "proficient", "high"}


class _Books:
    """册号筛选：g3s、g6x 等合法即可，不必预先列出。"""
    def __contains__(self, value):
        return curriculum_book.describe(value) is not None


FILTERS = {"subject": SUBJECTS, "kind": KINDS, "level": LEVELS, "book": _Books()}
# Old imports can contain a complete demonstration tree without any answer events.
# Prefer the event history, including points hidden by a later demo import.
STATE = """WITH history AS (
    SELECT r.student_id,e.kp_id,e.score_after,r.result,r.occurred_at,r.rowid AS seq
    FROM kg_review_record r JOIN kg_review_event e USING(attempt_id) WHERE r.student_id=?1
), evidence AS (
    SELECT student_id,kp_id,count(*) AS attempt_count,
           sum(result='correct') AS correct_count,min(occurred_at) AS first_seen_at,
           max(occurred_at) AS last_reviewed_at,max(CASE WHEN result='correct' THEN occurred_at END) AS last_correct_at,
           max(seq) AS latest FROM history GROUP BY student_id,kp_id
), state AS (
    SELECT h.student_id,h.kp_id,h.score_after AS mastery_score,e.attempt_count,e.correct_count,
           e.first_seen_at,e.last_reviewed_at,e.last_correct_at FROM evidence e JOIN history h ON h.seq=e.latest AND h.kp_id=e.kp_id
    UNION ALL
    SELECT student_id,kp_id,mastery_score,attempt_count,correct_count,first_seen_at,last_reviewed_at,last_correct_at
    FROM kg_user_knowledge WHERE student_id=?1 AND NOT EXISTS (SELECT 1 FROM history)
) """
POINT_QUERY = STATE + """SELECT p.kp_id,p.title,p.subject,p.category,p.kind,p.summary,
                       s.mastery_score,s.attempt_count,s.correct_count,s.first_seen_at,
                       s.last_reviewed_at,s.last_correct_at
                FROM state s JOIN kg_point p USING(kp_id)
                WHERE s.student_id=?1 AND p.active=1"""


def utc(milliseconds):
    if milliseconds is None:
        return None
    return datetime.fromtimestamp(milliseconds / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def point(row):
    kp, title, subject, category, kind, text, score, attempts, correct, first, latest, last_correct = row
    level, sufficient = mastery_status(score, attempts)
    return dict(id=f"kp:{kp}", node_type="knowledge", kp_id=kp, label=title, subject=subject,
                book=curriculum_book.of(kp),
                category=category, kind=kind, summary=text, mastery_score=score / 10000, level=level,
                attempt_count=attempts, correct_count=correct, evidence_sufficient=sufficient,
                first_seen_at=utc(first), last_reviewed_at=utc(latest), last_correct_at=utc(last_correct))


def points(db, student_id):
    return [point(row) for row in db.execute(POINT_QUERY + " ORDER BY p.kp_id", (student_id,))]


def books(db):
    """目录里已有的年级学期，供网页筛选。"""
    return curriculum_book.listing(curriculum_book.of(kp) for kp, in
                                   db.execute("SELECT kp_id FROM kg_point WHERE active=1"))


def summary(db, student_id, evaluated, book=None):
    rows = [(qid, at) for qid, at in db.execute("""SELECT qid,occurred_at
                FROM kg_review_record WHERE student_id=? AND mode='formal'""", (student_id,))
            if not book or curriculum_book.of(qid) == book]
    attempts, latest = len(rows), max((at for _, at in rows), default=None)
    return dict(knowledge_count=len(evaluated), attempt_count=attempts,
                knowledge_evidence_count=sum(p["attempt_count"] for p in evaluated),
                last_reviewed_at=utc(latest),
                by_subject=dict(Counter(p["subject"] for p in evaluated)),
                by_level=dict(Counter(p["level"] for p in evaluated)))


def graph(db, student_id, filters):
    book = filters.get("book")
    evaluated = [p for p in points(db, student_id) if not book or p["book"] == book]
    visible = {p["kp_id"]: p for p in evaluated if all(p[k] == v for k, v in filters.items())}
    ancestors = {}
    edges = []
    for p in visible.values():
        subject, category = p["subject"], p["category"]
        root, group = f"subject:{subject}", f"category:{subject}:{category}"
        if root not in ancestors:
            ancestors[root] = dict(id=root, node_type="category", label=SUBJECTS[subject], subject=subject)
        if group not in ancestors:
            ancestors[group] = dict(id=group, node_type="category", label=category, subject=subject, parent=root)
            edges.append(edge(root, group, "display_group"))
        p["parent"] = group
        edges.append(edge(group, p["id"], "display_group"))
    for source, target, relation in db.execute("SELECT source,target,relation FROM kg_edge ORDER BY source,target,relation"):
        if source in visible and target in visible:
            edges.append(edge(visible[source]["id"], visible[target]["id"], relation))
    # outline：教学目录（学科 → 单元 → 小节 → 知识点）和知识点之间的关系，知识树页面按它排版。
    return envelope(student_id, nodes=[*ancestors.values(), *visible.values()], edges=edges,
                    stats=summary(db, student_id, evaluated, book), visible_knowledge_count=len(visible),
                    books=books(db), book=book,
                    outline=knowledge_outline.load())


def envelope(student_id, **data):
    return dict(schema_version=1, student_id=student_id,
                generated_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                **data)


def edge(source, target, relation):
    return dict(id=f"{relation}|{source}|{target}", source=source, target=target, relation_type=relation)


def detail(db, student_id, kp):
    row = db.execute(POINT_QUERY + " AND p.kp_id=?", (student_id, kp)).fetchone()
    if row is None:
        return None
    related = db.execute(STATE + """SELECT p.kp_id,p.title,e.relation,e.source=? FROM kg_edge e
        JOIN kg_point p ON p.kp_id=CASE WHEN e.source=? THEN e.target ELSE e.source END
        JOIN state s ON s.kp_id=p.kp_id
        WHERE (e.source=? OR e.target=?) AND p.active=1 ORDER BY p.kp_id,e.relation""",
        (student_id, kp, kp, kp, kp))
    history = db.execute("""SELECT r.qid,r.occurred_at,r.result,c.response_json
        FROM kg_review_record r JOIN kg_review_event e USING(attempt_id)
        LEFT JOIN kg_review_receipt c USING(attempt_id)
        WHERE r.student_id=? AND e.kp_id=? ORDER BY r.occurred_at DESC,r.rowid DESC LIMIT 10""",
        (student_id,kp))
    recent = []
    for qid, at, result, receipt in history:
        saved = json.loads(receipt) if receipt else {}
        verdict = saved.get("verdict") or ("good" if result == "correct" else "wrong")
        recent.append(dict(qid=qid, at=utc(at), verdict=verdict))
    return envelope(student_id, point=point(row), recent=recent,
                    related=[dict(kp_id=k, label=t, relation_type=r, outgoing=bool(o))
                             for k,t,r,o in related])

def curriculum_outline(db, book=None):
    """Complete catalogue. Never join student state or mutate the cached book.

    book（如 g3s）只返回该年级学期；None 返回全部，并在单元名前标注册别。
    """
    outline = deepcopy(knowledge_outline.load())
    info = curriculum_book.describe(book)
    outline["book"] = info["label"] if info else "课程全貌"
    outline["book_id"] = book
    outline["books"] = books(db)
    subjects = {s["id"]: s for s in outline["subjects"]}
    units, groups = {}, {}
    main = curriculum_book.of(knowledge_outline.load().get("book", "")) or "g6x"
    for subject in subjects.values():
        if book and book != main:
            subject["units"] = []
        elif not book:
            for unit in subject["units"]:
                unit["title"] = "六下 · " + unit["title"]
    if book and book != main:
        outline["titles"], outline["earlier"] = {}, {}
    for kp, title, subject, category in db.execute(
            "SELECT kp_id,title,subject,category FROM kg_point WHERE active=1 ORDER BY kp_id"):
        if kp in outline["titles"] or (book and curriculum_book.of(kp) != book):
            continue
        key = kp.split(".")[2] if ".g3s." in kp else "other"
        uid = subject + ".extra." + key
        if uid not in units:
            name = ("单元 " if key.startswith("u") else "复习 ") + key[1:]
            prefix = "" if book else "三上 · "
            unit = dict(id=uid, title=prefix + name if key != "other" else "其他课程", groups=[])
            subjects[subject]["units"].append(unit)
            units[uid] = unit
        gid = uid + "." + category
        if gid not in groups:
            groups[gid] = dict(id=gid, title=category, points=[])
            units[uid]["groups"].append(groups[gid])
        groups[gid]["points"].append(kp)
        outline["titles"][kp] = title
    if book:
        outline["subjects"] = [s for s in outline["subjects"] if s["units"]]
        outline["relations"] = [r for r in outline["relations"]
                                if r["source"] in outline["titles"] and r["target"] in outline["titles"]]
    for src, dst, relation in db.execute("SELECT source,target,relation FROM kg_edge ORDER BY source,target"):
        if src in outline["titles"] and dst in outline["titles"]:
            note = "组成关系" if relation == "part_of" else ""
            outline["relations"].append(dict(source=src,target=dst,relation=relation,note=note))
    return outline
