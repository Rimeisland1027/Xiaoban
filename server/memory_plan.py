"""Replay formal evidence into one FSRS card per learner and knowledge point."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

import curriculum_book

sys.path.insert(0, str(Path(__file__).with_name('fsrs_vendor')))
try:
    from fsrs import Card, Scheduler, Rating
finally:
    sys.path.pop(0)

LIMIT = 5
SCHEDULER = Scheduler(desired_retention=.9, enable_fuzzing=False,
                      learning_steps=(timedelta(minutes=10),))
RATINGS = {'good': Rating.Good, 'wrong': Rating.Again, 'weak': Rating.Again,
           'partial': Rating.Again, 'assisted': Rating.Hard}


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def question_book(bank, qid):
    return curriculum_book.of(bank.get(qid, {}).get('_book')) or curriculum_book.of(qid)


def plan(db, student, now, bank, book=None):
    """book（如 g6x）只排该年级学期的知识点；None 表示全部。"""
    cards, seen, last = {}, {}, {}
    for kp,qid,result,at,receipt in db.execute("""
        SELECT e.kp_id,r.qid,r.result,r.occurred_at,c.response_json
        FROM kg_review_record r JOIN kg_review_event e USING(attempt_id)
        LEFT JOIN kg_review_receipt c USING(attempt_id)
        WHERE r.student_id=? AND r.mode='formal' AND r.occurred_at<=?
        ORDER BY r.occurred_at,r.rowid""",(student,now)):
        grade = json.loads(receipt or '{}').get('verdict') or ('good' if result=='correct' else 'wrong')
        if grade not in RATINGS or (book and curriculum_book.of(kp) != book):
            continue
        when = utc(at)
        card = cards.get(kp) or Card(card_id=len(cards)+1, due=when)
        card,_ = SCHEDULER.review_card(card, RATINGS[grade], review_datetime=when)
        if grade in ('wrong','partial','weak'):
            card.due = when + timedelta(minutes=10)
        elif grade=='assisted':
            card.due = when + timedelta(days=1)
        cards[kp] = card
        seen[qid] = at
        last[kp] = grade
    choices = {}
    if cards:
        for kp,title,qid in db.execute("""
            WITH current AS (SELECT m.qid,max(r.rowid) AS rev FROM kg_mapping m
              JOIN kg_catalog_release r USING(version) GROUP BY m.qid)
            SELECT m.kp_id,p.title,m.qid FROM kg_mapping m JOIN kg_point p USING(kp_id)
              JOIN kg_catalog_release r USING(version) JOIN current c ON c.qid=m.qid AND r.rowid=c.rev
            WHERE p.active=1 ORDER BY m.qid"""):
            if book and question_book(bank, qid) != book:
                continue
            if kp in cards and qid in bank and bank[qid].get('_evaluation_mode') not in ('manual_audio','manual_artifact'):
                choices.setdefault(kp, (title,[]))[1].append(qid)
    rows,queue = [],[]
    for kp in sorted(choices,key=lambda k:(cards[k].due,k)):
        title,ids = choices[kp]
        qid = min(ids,key=lambda q:(q in queue,seen.get(q,-1),q))
        card = cards[kp]
        due = round(card.due.timestamp()*1000)
        if due<=now and len(queue)<LIMIT and qid not in queue:
            queue.append(qid)
        rows.append(dict(kp_id=kp,title=title,qid=qid,subject=bank[qid]['_subject'],
                         book_id=curriculum_book.of(kp),
                         due=due,ready=due<=now,last=last[kp],stability=round(card.stability,2),
                         difficulty=round(card.difficulty,2),
                         recall=round(SCHEDULER.get_card_retrievability(card,utc(now)),3)))
    history=[]
    for sid,ended in db.execute("""SELECT session_id,ended_at FROM kg_review_session
            WHERE student_id=? AND lesson_id='daily' AND status='completed'
            ORDER BY ended_at DESC,rowid DESC""",(student,)):
        grades=[json.loads(raw).get('verdict') for qid,raw in db.execute(
            'SELECT qid,response_json FROM kg_review_receipt WHERE session_id=?',(sid,))
            if not book or question_book(bank, qid) == book]
        if not grades:
            continue
        history.append(dict(at=ended,good=grades.count('good'),assisted=grades.count('assisted'),
                            review=sum(g in ('wrong','partial','weak') for g in grades)))
        if len(history) == 5:
            break
    return dict(student_id=student,items=rows,queue=queue,history=history,
                due_count=sum(r['ready'] for r in rows))


def start(db, student, device, now, queue):
    sid='daily-'+uuid4().hex
    db.execute("""INSERT INTO kg_review_session VALUES (?,?,?,'daily',1,'formal',?,NULL,'active')""",
               (sid,student,device,now))
    db.execute("INSERT INTO kg_review_cursor VALUES (?,?,0,0,?)",(sid,json.dumps(queue),uuid4().hex))
    return sid
