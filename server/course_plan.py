"""One durable lesson cursor per student/device/period. Caller owns the transaction."""
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from knowledge_store import connect
import knowledge_review as review
import memory_plan
import curriculum_book


def local_selection(database):
    # Only the local development installation has the adjacent 8092 database.
    root = Path(database).resolve().parent
    path = root.parent / "xiaoban-dev.db"
    if root.name != "knowledge-dev" or not path.is_file():
        return None, None
    with connect(path, readonly=True) as source:
        source.execute("BEGIN")
        row = source.execute("SELECT lesson_id,period_no FROM selection WHERE id=1").fetchone()
        legacy = source.execute("""SELECT lesson_id,period_no,stage,updated,idx,qid,modules,
            attempt,first_answer,followup FROM session WHERE student='default'""").fetchone()
    return row, legacy


def day(ms):
    return datetime.fromtimestamp(ms / 1000).date()


def errors(db, student, bank, book=None):
    latest = {}
    for qid, result, receipt in db.execute("""SELECT r.qid,r.result,c.response_json
            FROM kg_review_record r LEFT JOIN kg_review_receipt c USING(attempt_id)
            WHERE r.student_id=? AND r.mode='formal' ORDER BY r.occurred_at DESC,r.rowid DESC""",(student,)):
        if qid in bank and qid not in latest and (not book or curriculum_book.of(bank[qid].get('_book','')) == book):
            latest[qid] = json.loads(receipt or '{}').get('verdict') or result
    return [q for q,g in latest.items() if g in ('weak','partial','wrong','incorrect','fuzzy')]


def setup(db):
    # Cancelled sessions without a bookmark are intentionally abandoned.
    db.execute("""CREATE TABLE IF NOT EXISTS kg_bookmark (
        session_id TEXT PRIMARY KEY REFERENCES kg_review_session,
        paused INTEGER NOT NULL DEFAULT 0, warm INTEGER NOT NULL DEFAULT 0,
        initial_state TEXT, initial_position INTEGER NOT NULL DEFAULT 0)""")


def pause(db, active, now):
    setup(db)
    sid = active['session_id']
    db.execute("""INSERT INTO kg_bookmark(session_id,paused) VALUES (?,1)
                  ON CONFLICT(session_id) DO UPDATE SET paused=1""",(sid,))
    db.execute("""UPDATE kg_review_session SET status='cancelled',ended_at=max(?,started_at)
                  WHERE session_id=? AND status='active'""",(now,sid))


def begin(db, periods, device, student, key, legacy, active, mode, now):
    setup(db)
    bank = review.tutor._qindex
    wrong = mode == 'wrong'
    # 热身旧题和错题只取所选课时同一年级学期，不同册互不混用。
    book = curriculum_book.of(key[0]) if key else None
    if wrong:
        # 错题进度按册分开保存：wrong（未选课）、wrong-g6x……
        key = ('wrong-'+book if book else 'wrong',1)
    if not key or (not wrong and key not in periods):
        return dict(say='请先在网页上选择课时。')
    lesson, number = key
    rows = db.execute("""SELECT s.session_id,status,ended_at,b.paused
        FROM kg_review_session s LEFT JOIN kg_bookmark b USING(session_id)
        WHERE device_id=? AND student_id=? AND lesson_id=? AND period_no=?
        AND mode='formal' AND s.session_id NOT LIKE 'single:%' ORDER BY s.rowid DESC""",
        (device,student,lesson,number)).fetchall()
    saved = next((sid for sid,status,_,paused in rows if status=='active' or paused),None)
    if mode=='restart':
        if not periods[key] or any(q not in bank for q in periods[key]):
            return dict(say='课时题库还没准备好。')
        for old,status,_,paused in rows:
            if status=='active':
                pause(db,dict(session_id=old),now)
                active=None
            if paused or status=='active':
                db.execute('UPDATE kg_bookmark SET paused=0 WHERE session_id=?',(old,))
        saved=None
        legacy=None
    if mode!='restart' and not saved and not wrong and any(status=='completed' and day(end)==day(now)
                                         for _,status,end,_ in rows):
        return dict(say='今日复习已经完成啦！', complete=True)
    pos, warm, state = 0, [], None
    if not saved:
        if wrong:
            base = errors(db,student,bank,book)[:memory_plan.LIMIT]
            if not base:
                return dict(say='目前没有需要重练的错题。')
        else:
            base = list(periods[key])
            if not rows and legacy and legacy[:2]==key:
                _,_,stage,updated,idx,qid,modules,attempt,first,follow = legacy
                if stage=='done' and day(updated*1000)==day(now):
                    return dict(say='今日复习已经完成啦！', complete=True)
                if stage=='review' and sorted(json.loads(modules))==sorted(base) and 0<=idx<len(base) and json.loads(modules)[idx]==qid:
                    base = json.loads(modules)
                    pos = idx
                    state = dict(attempt=attempt or 0,first_answer=first or '',followup=follow or '')
                    if (follow or '').startswith(('poem:','guide:')):
                        state = json.loads(follow.split(':',1)[1])
            if mode in ('mixed','preview') and state is None:
                plan = memory_plan.plan(db,student,now,bank,book)
                due = {r['kp_id'] for r in plan['items'] if r['ready']}
                missed = set(errors(db,student,bank,book))
                # Cover each due point once, preferring the original missed question.
                seen = set()
                for row in plan['items']:
                    kp = row['kp_id']
                    if kp not in due or kp in seen:
                        continue
                    seen.add(kp)
                    original = next((q for q, in db.execute("""SELECT e.qid FROM kg_review_event e
                        JOIN kg_review_record r USING(attempt_id) WHERE r.student_id=? AND e.kp_id=?
                        AND r.mode='formal' ORDER BY r.occurred_at DESC""",(student,kp))
                        if q in missed and q not in base and q not in warm),None)
                    candidate = original or row['qid']
                    if candidate not in base and candidate not in warm:
                        warm.append(candidate)
                    if len(warm)==memory_plan.LIMIT:
                        break
        if not base or any(q not in bank for q in base):
            return dict(say='课时题库还没准备好。')
    if mode=='preview':
        title = review.tutor.find_lesson(lesson)['title']
        if saved:
            queue, pos = review.saved_queue(db, saved)
        else:
            queue = warm + base
        if saved or state:
            message = f"《{title}》练到第{pos+1}题了，要接着练吗？"
        else:
            message = (f"先复习{len(warm)}道旧题，再练《{title}》，现在开始吗？" if warm
                       else f"今天练《{title}》，现在开始吗？")
        out = dict(invite=message,say=message,resume=bool(saved or state),due=len(warm))
        return review.prefetch(out, queue, pos)
    if active and active['session_id'] != saved:
        pause(db,active,now)
    if saved:
        sid = saved
        db.execute("UPDATE kg_review_session SET status='active',ended_at=NULL WHERE session_id=?",(sid,))
        db.execute("UPDATE kg_bookmark SET paused=0 WHERE session_id=?",(sid,))
    else:
        sid = 'course-'+uuid4().hex
        db.execute("INSERT INTO kg_review_session VALUES (?,?,?,?,?,'formal',?,NULL,'active')",
                   (sid,student,device,lesson,number,now))
        db.execute("INSERT INTO kg_bookmark VALUES (?,0,?,?,?)",
                   (sid,len(warm),json.dumps(state) if state else None,pos))
        db.execute("INSERT INTO kg_review_cursor VALUES (?,?,?,?,?)",
                   (sid,json.dumps(warm+base),pos,int(bool(state and state['attempt'])),uuid4().hex))
    session = dict(session_id=sid,student_id=student,lesson_id=lesson,period_no=number,status='active')
    queue,pos,_,_ = review.cursor(db,session,periods)
    meta = db.execute("SELECT warm FROM kg_bookmark WHERE session_id=?",(sid,)).fetchone()
    count = meta[0] if meta else 0
    skipped_warmup = mode=='new' and pos<count
    if skipped_warmup:
        pos = count
        db.execute("UPDATE kg_review_cursor SET position=?,retried=0,turn_id=? WHERE session_id=?",
                   (pos,uuid4().hex,sid))
    out = review.current(db,session,periods)
    if skipped_warmup:
        intro = '好，跳过旧题，开始复习新课。'
    elif saved or state:
        intro = f"接着练第{pos+1}题。"
    elif warm:
        intro = f"先复习{len(warm)}道旧题，再练新课。"
    else:
        intro = '我们来练错题。' if wrong else f"这节课有{len(base)}道题。"
    out['say'] = intro + out['say']
    return out

