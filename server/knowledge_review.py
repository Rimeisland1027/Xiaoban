"""Formal review transitions. Caller authenticates the device and owns one write transaction."""
import hmac
import json
import logging
from uuid import uuid4

import knowledge_mastery as mastery
import xiaoban_service as tutor

log = logging.getLogger(__name__)


class ReviewConflict(ValueError):
    pass


def prefetch(reply, queue, position=0):
    """Only the device gets this hint. Preparing a future card would update the screen."""
    if not 0 <= position < len(queue):
        return reply
    q = tutor._qindex.get(queue[position])
    if not q:
        return reply
    # Mirror question_payload's mode without generating a card, image or grading data.
    mode = {'英语': 'english', '数学': 'math'}.get(q.get('_subject'))
    if not mode:
        mode = ('reading' if tutor.reading_items(q) else
                'chinese_character_choice' if tutor.hanzi_choice_options(q) else 'text')
    reply['prefetch'] = dict(qid=q['qid'], say=tutor.speech_stem(q),
                             book=q.get('_book', ''), answer_mode=mode)
    return reply


def saved_queue(db, sid):
    """Peek at a bookmark without creating a cursor or resuming the session."""
    row = db.execute("SELECT queue_json,position FROM kg_review_cursor WHERE session_id=?",
                     (sid,)).fetchone()
    return (json.loads(row[0]), row[1]) if row else ([], 0)


def _audio_fields(reply, queue, position):
    if not reply.get('done') and position < len(queue):
        reply['spoken_stem'] = tutor.speech_stem(tutor._qindex[queue[position]])
        prefetch(reply, queue, position + 1)


def prompt(qid, position, total, session_id, turn_id, prefix=""):
    q = tutor._qindex[qid]
    data = tutor.question_payload(q, say=prefix + tutor.speech_stem(q))
    return dict(data, ok=True, index=position + 1, total=total,
                session_id=session_id, attempt_id=turn_id)


def cursor(db, session, periods):
    sid = session["session_id"]
    if session["status"] != "active":
        raise ReviewConflict("Session is closed")
    row = db.execute("""SELECT queue_json,position,retried,turn_id
                        FROM kg_review_cursor WHERE session_id=?""", (sid,)).fetchone()
    if row:
        return json.loads(row[0]), *row[1:]
    queue = periods[(session["lesson_id"], session["period_no"])]
    turn = uuid4().hex
    db.execute("INSERT INTO kg_review_cursor VALUES (?,?,0,0,?)", (sid, json.dumps(queue), turn))
    return queue, 0, 0, turn


def restore(reply,state,prefix=''):
    poem=state.get('poem',{})
    if poem.get('last'):
        reply.update(say=prefix+poem['last'],display_text=poem['shown'],listen_policy=poem['policy'])
    elif state.get('followup') or state.get('help_prompt'):
        reply['say']=prefix+(state.get('followup') or state['help_prompt'])


def current(db, session, periods):
    queue, position, _, turn = cursor(db, session, periods)
    reply = prompt(queue[position], position, len(queue), session["session_id"], turn)
    state = retry_state(db,session["session_id"],position)
    restore(reply,state)
    _audio_fields(reply, queue, position)
    # A board in standby consumes the revision without displaying its card.
    # A resumed question must therefore publish a fresh revision, even for the same URL.
    screen(db, session["session_id"], reply, resume=True)
    return reply


def screen(db, sid, reply, *, resume=False):
    path = reply.get("card_url") or ""
    db.execute("""INSERT INTO kg_review_screen VALUES (?,
                  (SELECT coalesce(max(rev),999999999)+1 FROM kg_review_screen), ?)
                  ON CONFLICT(session_id) DO UPDATE SET rev=excluded.rev,card_path=excluded.card_path
                  WHERE card_path<>excluded.card_path OR ?""", (sid, path, resume))


def record(db, session, attempt, qid, result, now, *, neutral=False):
    student = session["student_id"]
    # The most recently published catalogue containing this qid supplies its snapshot.
    rows = db.execute("""SELECT version,kp_id,weight_bp FROM kg_mapping WHERE qid=? AND version=(
        SELECT r.version FROM kg_catalog_release r JOIN kg_mapping m ON m.version=r.version
        WHERE m.qid=? ORDER BY r.rowid DESC LIMIT 1) ORDER BY kp_id""", (qid, qid)).fetchall()
    db.execute("""INSERT INTO kg_review_record(attempt_id,session_id,student_id,qid,result,
                  occurred_at,recorded_at,mapping_version,scoring_version) VALUES (?,?,?,?,?,?,?,?,?)""",
               (attempt, session["session_id"], student, qid, result, now, now,
                rows[0][0] if rows else None, mastery.VERSION))
    for version, point, weight in rows:
        # Build the affected aggregate from traceable attempts, ignoring demo rows.
        prior = db.execute("""SELECT e.score_after,r.occurred_at,r.result
            FROM kg_review_event e JOIN kg_review_record r USING(attempt_id)
            WHERE r.student_id=? AND e.kp_id=? ORDER BY r.rowid""", (student, point)).fetchall()
        before = prior[-1][0] if prior else mastery.INITIAL
        after = before if neutral else mastery.score_after(before, weight, result)
        db.execute("INSERT INTO kg_review_event VALUES (?,?,?,?,?,?,?)",
                   (attempt, qid, version, point, weight, before, after))
        prior.append((after, now, result))
        times = [row[1] for row in prior]
        correct = [row[1] for row in prior if row[2] == "correct"]
        db.execute("""INSERT INTO kg_user_knowledge VALUES (?,?,?,?,?,?,?,?,?)
                      ON CONFLICT(student_id,kp_id) DO UPDATE SET mastery_score=excluded.mastery_score,
                      attempt_count=excluded.attempt_count,correct_count=excluded.correct_count,
                      first_seen_at=excluded.first_seen_at,last_reviewed_at=excluded.last_reviewed_at,
                      last_correct_at=excluded.last_correct_at,scoring_version=excluded.scoring_version""",
                   (student, point, after, len(times), len(correct), min(times), max(times),
                    max(correct, default=None), mastery.VERSION))
    return "mapped" if rows else "unmapped"


def submit(db, session, data, periods, credential, now):
    sid = session["session_id"]
    attempt, qid, text = (data[k] for k in ("attempt_id", "qid", "text"))
    digest = hmac.digest(credential.encode(), text.encode("utf-8"), "sha256").hex()
    saved = db.execute("""SELECT session_id,qid,request_digest,response_json FROM kg_review_receipt
                          WHERE attempt_id=?""", (attempt,)).fetchone()
    if saved:
        if saved[:3] != (sid, qid, digest):
            raise ReviewConflict("Attempt payload conflict")
        if session["status"] == "cancelled":
            raise ReviewConflict("Session was cancelled")
        log.info("Formal review replay %s", attempt)
        result = json.loads(saved[3])
        result.pop("_retry",None)
        result.pop("_deferred",None)
        return result
    queue, pos, retried, turn = cursor(db, session, periods)
    if turn != attempt or queue[pos] != qid:
        raise ReviewConflict("Expired turn or question")
    q = tutor._qindex[qid]
    if (session["lesson_id"]=="daily" or sid.startswith("course-") or tutor.poem_coach.supported(q)
            or tutor.review_commands.command(text) or retry_state(db,sid,pos).get('help_prompt')):
        queue = list(queue)
        return daily_submit(db,session,queue,pos,turn,digest,text,now)
    verdict = tutor.evaluate_answer(q, text) if text.strip() else "unclear"
    mapping = "unassessed"
    if verdict in ("good", "weak"):
        mapping = record(db, session, attempt, qid, "correct" if verdict == "good" else "incorrect", now)
    next_turn = uuid4().hex
    if verdict == "unscorable":
        reply = tutor.question_payload(q, say=tutor.unscorable_feedback(q))
        reply.update(index=pos+1, total=len(queue), unscorable=True)
    elif verdict in ("repeat", "unclear") or (verdict in ("weak", "fuzzy") and not retried):
        if verdict == "repeat":
            reply = prompt(qid, pos, len(queue), sid, next_turn, "好，再说一遍：")
        else:
            reply = tutor.retry_payload(q, text, verdict)
            reply.update(index=pos+1, total=len(queue))
        retried = int(retried or verdict in ("weak", "fuzzy"))
    else:
        pos += 1
        retried = 0
        if verdict == "good":
            prefix = "答对了。"
        elif verdict == "skip":
            prefix = "好，换一个。"
        else:
            prefix = tutor.wrong_explanation(q)
        if pos < len(queue):
            reply = prompt(queue[pos], pos, len(queue), sid, next_turn, prefix)
        else:
            reply = {"done": True, "say": prefix + "今天就复习到这儿了。"}
            db.execute("""UPDATE kg_review_session SET status='completed', ended_at=max(started_at,?)
                          WHERE session_id=?""", (now, sid))
    reply.update(ok=True, session_id=sid, attempt_id=None if reply.get("done") else next_turn,
                 knowledge_status=mapping)
    _audio_fields(reply, queue, pos)
    db.execute("UPDATE kg_review_cursor SET position=?,retried=?,turn_id=? WHERE session_id=?",
               (pos, retried, next_turn, sid))
    db.execute("INSERT INTO kg_review_receipt VALUES (?,?,?,?,?)",
               (attempt, sid, qid, digest, json.dumps(reply, ensure_ascii=False)))
    screen(db, sid, reply)
    return reply


def retry_state(db,sid,pos):
    prior = db.execute("""SELECT response_json FROM kg_review_receipt
                          WHERE session_id=? ORDER BY rowid DESC LIMIT 1""",(sid,)).fetchone()
    if prior:
        last = json.loads(prior[0])
        if last.get("index")==pos+1:
            return last.get("_retry") or {"attempt":0}
    elif sid.startswith("course-"):
        row = db.execute("SELECT initial_state FROM kg_bookmark WHERE session_id=? AND initial_position=?",
                         (sid,pos)).fetchone()
        if row and row[0]:
            return json.loads(row[0])
    return {"attempt":0}


def deferred_state(db,sid,qid):
    # Only the latest submission for this question can still be pending.
    row=db.execute("""SELECT response_json FROM kg_review_receipt
        WHERE session_id=? AND qid=? ORDER BY rowid DESC LIMIT 1""",(sid,qid)).fetchone()
    return json.loads(row[0]).get('_deferred') if row else None


def daily_submit(db, session, queue, pos, attempt, digest, text, now):
    """Reuse question grading and persist intermediate prompts without counting them."""
    sid = session['session_id']
    qid = queue[pos]
    q = tutor._qindex[qid]
    state = retry_state(db,sid,pos)
    later = tutor.review_commands.command(text)=='later'
    turn = uuid4().hex
    mapping = 'unassessed'
    deferred = None
    if later:
        out = dict(tutor.question_payload(q),say='只剩这一题了，可以继续试试，也可以说暂停复习或跳过。')
        restore(out,state,out['say'])
    else:
        out = tutor.debug_answer(q,state,text) if text.strip() else dict(
            tutor.question_payload(q),say='我没听清，请再说一次。')
    if out.get("verdict") in ("unclear","unscorable") and sid.startswith("course-"):
        out = dict(tutor.question_payload(q),say="这次没能判断，可以再说一次，或者说下一题。")
    if later and pos+1<len(queue):
        deferred=state
        queue.append(queue.pop(pos))
        db.execute("UPDATE kg_review_cursor SET queue_json=? WHERE session_id=?",(json.dumps(queue),sid))
        # Moving a warm-up question must not turn the first new question into a warm-up.
        db.execute("UPDATE kg_bookmark SET warm=warm-1 WHERE session_id=? AND warm>?",(sid,pos))
        prefix='好，这题放到最后。'
        reply=prompt(queue[pos],pos,len(queue),sid,turn,prefix)
        state=deferred_state(db,sid,queue[pos])
        if state:
            restore(reply,state,prefix)
    elif not out.get('done'):
        reply = dict(out,index=pos+1,total=len(queue))
        reply.pop('verdict',None)
        reply.pop('first_answer',None)
    else:
        grade = {'weak':'wrong','fuzzy':'partial'}.get(out.get('verdict'),out.get('verdict'))
        if grade in ('good','partial','assisted','wrong'):
            mapping = record(db,session,attempt,qid,'correct' if grade=='good' else 'incorrect',
                             now,neutral=grade in ('partial','assisted'))
        prior = [(key,json.loads(raw).get("verdict")) for key,raw in db.execute(
            "SELECT qid,response_json FROM kg_review_receipt WHERE session_id=? ORDER BY rowid", (sid,))]
        results = [(key,g) for key,g in prior if g] + [(qid,grade)]
        grades = [g for _,g in results]
        streak = 0
        for g in reversed(grades):
            if g != "good":
                break
            streak += 1
        warm = 0
        if sid.startswith('course-') and not session['lesson_id'].startswith('wrong'):
            warm = db.execute("SELECT warm FROM kg_bookmark WHERE session_id=?",(sid,)).fetchone()[0]
            if tutor.poem_coach.supported(q) and qid in queue[pos+1:]:
                queue[pos+1:] = [item for item in queue[pos+1:] if item!=qid]
                db.execute("UPDATE kg_review_cursor SET queue_json=? WHERE session_id=?",(json.dumps(queue),sid))
            elif grade in ('partial','wrong') and pos>=warm and queue.count(qid)==1 and not tutor.poem_coach.supported(q):
                queue.append(qid)
                db.execute("UPDATE kg_review_cursor SET queue_json=? WHERE session_id=?",(json.dumps(queue),sid))
        pos += 1
        state = None
        if pos < len(queue):
            feedback = f"连续答对{streak}题，真棒！" if streak >= 2 else out['say']
            state=deferred_state(db,sid,queue[pos])
            if state:
                feedback += '现在来做刚才留的题。'
            elif pos==warm:
                feedback += "热身结束，开始新课。"
            elif queue[pos] in queue[:pos]:
                feedback += "这道题再练一次。"
            reply = prompt(queue[pos],pos,len(queue),sid,turn,feedback+' ')
            if state:
                restore(reply,state,feedback+' ')
        else:
            grades = list(dict(results).values())
            good = grades.count("good")
            assisted = grades.count("assisted")
            review = sum(g in ("partial","wrong","weak") for g in grades)
            skipped = len(grades) - good - assisted - review
            summary = f"这轮共{len(grades)}题，独立答对{good}题。"
            if assisted:
                summary += f"在提示下完成{assisted}题。"
            if review:
                summary += f"还有{review}题要再练练。"
            if skipped:
                summary += f"{skipped}题没计分。"
            if good == len(grades) and good >= 2:
                summary += "全部答对，真棒！"
            reply = dict(done=True, say=out['say']+' '+summary, display_text=summary)
            db.execute("UPDATE kg_review_session SET status='completed',ended_at=max(started_at,?) WHERE session_id=?",(now,sid))
        reply['verdict'] = grade
    reply.update(ok=True,session_id=sid,attempt_id=None if reply.get('done') else turn,knowledge_status=mapping)
    _audio_fields(reply, queue, pos)
    db.execute('UPDATE kg_review_cursor SET position=?,retried=?,turn_id=? WHERE session_id=?',
               (pos,int(bool(state)),turn,sid))
    db.execute('INSERT INTO kg_review_receipt VALUES (?,?,?,?,?)',
               (attempt,sid,qid,digest,json.dumps(dict(reply,_retry=state,_deferred=deferred),ensure_ascii=False)))
    screen(db,sid,reply)
    return reply
