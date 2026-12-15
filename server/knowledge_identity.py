"""Loopback API for guardian authorization and device review-session binding."""
import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from knowledge_curriculum import load_periods
import knowledge_graph as graph
import knowledge_review as review
import memory_plan
import course_plan
import curriculum_book
from knowledge_store import connect, transaction

PREFIX = "/api/knowledge/v1"


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def token_digest(token):
    return sha256(token.encode("utf-8")).hexdigest()


def now_ms():
    return time.time_ns() // 1_000_000


def provision(db, role, guardian_id=None):
    """Create a credential from a trusted local operator command."""
    identifier, token = uuid4().hex, secrets.token_urlsafe(32)
    with transaction(db):
        if role == "guardian":
            db.execute("INSERT INTO kg_guardian(guardian_id,token_hash) VALUES (?,?)",
                       (identifier, token_digest(token)))
        elif role == "device":
            if not db.execute("SELECT 1 FROM kg_guardian WHERE guardian_id=? AND active=1",
                              (guardian_id,)).fetchone():
                raise ValueError("Active guardian required")
            db.execute("INSERT INTO kg_device(device_id,guardian_id,token_hash) VALUES (?,?,?)",
                       (identifier, guardian_id, token_digest(token)))
        else:
            raise ValueError("Unknown credential role")
    return {f"{role}_id": identifier, "token": token}


def authenticate(db, authorization, role):
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 128:
        raise ApiError(401, "Bearer credential required")
    digest = token_digest(token)
    if role == "guardian":
        row = db.execute("""SELECT guardian_id FROM kg_guardian
                            WHERE token_hash=? AND active=1""", (digest,)).fetchone()
    elif role == "device":
        row = db.execute("""SELECT d.device_id, d.guardian_id FROM kg_device AS d JOIN kg_guardian AS g
                            USING(guardian_id) WHERE d.token_hash=? AND d.active=1 AND g.active=1""",
                         (digest,)).fetchone()
    else:
        raise ValueError("Unknown credential role")
    if row is None:
        raise ApiError(401, "Invalid credential")
    return tuple(row)


def guardian_students(db, guardian_id, student_id=None):
    rows = db.execute("""SELECT s.student_id,s.display_name,s.grade FROM kg_guardian_student AS gs
                         JOIN kg_student AS s USING(student_id)
                         WHERE gs.guardian_id=? AND s.active=1
                           AND (? IS NULL OR s.student_id=?)
                         ORDER BY s.created_at,s.student_id""",
                      (guardian_id, student_id, student_id))
    return [dict(zip(("student_id", "display_name", "grade"), row)) for row in rows]


def require_student(db, guardian_id, student_id):
    """Authorization guard shared by future student graph, point and summary reads."""
    if not student_id:
        raise ApiError(404, "Student not found")
    students = guardian_students(db, guardian_id, student_id)
    if not students:
        raise ApiError(404, "Student not found")
    return students[0]


def required_string(payload, key, limit=80):
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ApiError(400, f"Invalid {key}")
    return value.strip()


def create_student(db, guardian_id, payload):
    name = required_string(payload, "display_name")
    grade = required_string(payload, "grade", 20) if "grade" in payload else None
    student_id = uuid4().hex
    db.execute("""INSERT INTO kg_student(student_id,display_name,grade,created_at)
                  VALUES (?,?,?,?)""", (student_id, name, grade, now_ms()))
    db.execute("INSERT INTO kg_guardian_student VALUES (?,?)", (guardian_id, student_id))
    return require_student(db, guardian_id, student_id)


def daily_matches(db, sid, book):
    # Old daily bookmarks don't store a book. Check the entire saved queue
    # before offering it, including questions that haven't been asked yet.
    queue, pos = review.saved_queue(db, sid)
    bank = review.tutor._qindex
    return 0 <= pos < len(queue) and all(
        qid in bank and (not book or memory_plan.question_book(bank, qid) == book)
        for qid in queue)


def matches_selection(db, session, student, key):
    if student and student != session["student_id"]:
        return False
    book = curriculum_book.of(key[0]) if key else None
    if session["lesson_id"] == "daily":
        return daily_matches(db, session["session_id"], book)
    if session["lesson_id"].startswith("wrong"):
        return session["lesson_id"] == ("wrong-" + book if book else "wrong")
    return not key or key == (session["lesson_id"], session["period_no"])


def automatic(session):
    # The explicit /device/start protocol queues a new selection until cancel.
    return session["session_id"].startswith(("daily-", "course-"))


def queue_selection(db, guardian_id, payload, periods):
    device_id = required_string(payload, "device_id")
    student_id = required_string(payload, "student_id")
    lesson_id = required_string(payload, "lesson_id")
    period_no = payload.get("period_no")
    require_student(db, guardian_id, student_id)
    if not db.execute("SELECT 1 FROM kg_device WHERE device_id=? AND guardian_id=? AND active=1",
                      (device_id, guardian_id)).fetchone():
        raise ApiError(404, "Device not found")
    if type(period_no) is not int or not periods.get((lesson_id, period_no)):
        raise ApiError(400, "Lesson or period not found")
    active = device_session(db, device_id, guardian_id)
    if active and automatic(active) and not matches_selection(db, active, student_id, (lesson_id, period_no)):
        course_plan.pause(db, active, now_ms())
    selection_id = uuid4().hex
    db.execute("""INSERT INTO kg_device_selection VALUES (?,?,?,?,?)
                  ON CONFLICT(device_id) DO UPDATE SET selection_id=excluded.selection_id,
                    student_id=excluded.student_id, lesson_id=excluded.lesson_id, period_no=excluded.period_no""",
               (device_id, selection_id, student_id, lesson_id, period_no))
    return {"selection_id": selection_id}


def pending_selection(db, device_id, guardian_id):
    row = db.execute("""SELECT selection_id,student_id,lesson_id,period_no
                        FROM kg_device_selection WHERE device_id=?""", (device_id,)).fetchone()
    if row is None:
        raise ApiError(404, "Pending selection not found")
    require_student(db, guardian_id, row[1])
    return dict(zip(("selection_id", "student_id", "lesson_id", "period_no"), row))


def device_session(db, device_id, guardian_id, session_id=None):
    row = db.execute("""SELECT session_id,student_id,lesson_id,period_no,started_at,status
                        FROM kg_review_session WHERE device_id=? AND mode='formal'
                          AND ((? IS NULL AND status='active') OR session_id=?)""",
                     (device_id, session_id, session_id)).fetchone()
    if row is None:
        return None
    require_student(db, guardian_id, row[1])
    return dict(zip(("session_id", "student_id", "lesson_id", "period_no", "started_at", "status"), row))


def start_session(db, device_id, guardian_id, selection_id, periods):
    existing = device_session(db, device_id, guardian_id, selection_id)
    if existing:
        if existing["status"] != "active":
            raise ApiError(409, "Session is closed")
        return existing
    if device_session(db, device_id, guardian_id):
        raise ApiError(409, "Device already has an active session")
    pending = pending_selection(db, device_id, guardian_id)
    if pending["selection_id"] != selection_id:
        raise ApiError(409, "Selection has changed")
    if not periods.get((pending["lesson_id"], pending["period_no"])):
        raise ApiError(409, "Selected lesson or period is unavailable")
    db.execute("""INSERT INTO kg_review_session
                  VALUES (?,?,?,?,?,'formal',?,NULL,'active')""",
               (selection_id, pending["student_id"], device_id,
                pending["lesson_id"], pending["period_no"], now_ms()))
    db.execute("DELETE FROM kg_device_selection WHERE device_id=?", (device_id,))
    return device_session(db, device_id, guardian_id, selection_id)


class IdentityHandler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_payload(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
        except (ValueError, RecursionError):
            raise ApiError(400, "Invalid request body") from None
        return data

    def payload(self, required, optional=()):
        data = self.request_payload
        if not set(required) <= data.keys() or data.keys() - set(required) - set(optional):
            raise ApiError(400, "Invalid request fields")
        return data

    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def dispatch(self):
        path = urlsplit(self.path).path
        try:
            if not path.startswith(PREFIX + "/"):
                raise ApiError(404, "Route not found")
            if self.command == "POST":
                self.request_payload = self.read_payload()
            with connect(self.server.database, readonly=self.command == "GET") as db:
                if self.command == "GET":
                    # Keep all authorization and result reads on one snapshot.
                    db.execute("BEGIN")
                    status, data = self.read_route(db, path[len(PREFIX):], urlsplit(self.path).query)
                else:
                    with transaction(db):
                        status, data = self.write_route(db, path[len(PREFIX):])
        except ApiError as exc:
            self.send_json(exc.status, {"error": str(exc)})
        except review.ReviewConflict as exc:
            self.send_json(409, {"error": str(exc)})
        except (OSError, RuntimeError, ValueError, KeyError):
            self.log_error("Review operation failed before commit")
            self.send_json(503, {"error": "Review unavailable; retry this turn"})
        except sqlite3.Error:
            self.log_error("Identity database operation failed")
            self.send_json(503, {"error": "Identity storage unavailable"})
        else:
            if path == PREFIX + "/device/answer":
                self.log_message("Formal answer committed or replayed: %s", data["knowledge_status"])
            self.send_json(status, data)

    def read_route(self, db, path, query=""):
        auth = self.headers.get("Authorization", "")
        local = path in ("/local/students", "/local/outline") or path.startswith("/local/students/")
        if local:
            if self.headers.get("Host", "").partition(":")[0] not in ("127.0.0.1", "localhost"):
                raise ApiError(403, "Local access only")
            path = path.removeprefix("/local")
        if path == "/outline" and local:
            return 200, graph.curriculum_outline(db, self.book_param(query))
        if path == "/students" and local:
            rows = db.execute("SELECT student_id,display_name,grade FROM kg_student WHERE active=1 ORDER BY created_at,student_id")
            return 200, {"students": [dict(zip(("student_id","display_name","grade"), row)) for row in rows]}
        if path == "/students":
            guardian_id, = authenticate(db, auth, "guardian")
            return 200, {"students": guardian_students(db, guardian_id)}
        if path.startswith("/students/"):
            parts = path.removeprefix("/students/").split("/")
            student_id = unquote(parts[0])
            if local:
                row = db.execute("SELECT student_id,display_name,grade FROM kg_student WHERE student_id=? AND active=1",
                                 (student_id,)).fetchone()
                if not row:
                    raise ApiError(404, "Student not found")
                student = dict(zip(("student_id","display_name","grade"), row))
            else:
                guardian_id, = authenticate(db, auth, "guardian")
                student = require_student(db, guardian_id, student_id)
            if len(parts) == 1:
                return 200, student
            if parts[1:] == ["memory"]:
                book = self.book_param(query)
                out = memory_plan.plan(db,student_id,now_ms(),review.tutor._qindex,book)
                return 200, dict(out, book=book, books=graph.books(db))
            if parts[1:] == ["graph"]:
                try:
                    params = parse_qs(query, keep_blank_values=True, max_num_fields=3)
                except ValueError:
                    raise ApiError(400, "Invalid graph filters") from None
                if any(key not in graph.FILTERS or len(values) != 1 or values[0] not in graph.FILTERS[key]
                       for key, values in params.items()):
                    raise ApiError(400, "Invalid graph filters")
                return 200, graph.graph(db, student_id, {key: values[0] for key, values in params.items()})
            if parts[1:] == ["summary"]:
                return 200, graph.envelope(student_id, stats=graph.summary(db, student_id, graph.points(db, student_id)))
            if len(parts) == 3 and parts[1] == "points":
                result = graph.detail(db, student_id, unquote(parts[2]))
                if result:
                    return 200, result
                raise ApiError(404, "Point not found")
        if path == "/device/selection":
            pending = pending_selection(db, *authenticate(db, auth, "device"))
            lesson = review.tutor.find_lesson(pending["lesson_id"])
            return 200, dict(pending, lesson_title=lesson["title"] if lesson else pending["lesson_id"])
        if path == "/device/session":
            device, guardian = authenticate(db, auth, "device")
            active = device_session(db, device, guardian)
            web_key, _ = course_plan.local_selection(self.server.database)
            student, key = self.device_selection(db, device, web_key)
            if active and automatic(active) and not matches_selection(db, active, student, key):
                active = None
            return 200, {"session":active, "web_course":bool(web_key)}
        raise ApiError(404, "Route not found")

    @staticmethod
    def book_param(query):
        """?book=g6x 之类的年级学期筛选；缺省表示全部。"""
        try:
            values = parse_qs(query or "", max_num_fields=3).get("book", [])
        except ValueError:
            raise ApiError(400, "Invalid book") from None
        if len(values) > 1 or (values and not curriculum_book.describe(values[0])):
            raise ApiError(400, "Invalid book")
        return values[0] if values else None

    @staticmethod
    def device_selection(db, device, web_key):
        row = db.execute("SELECT student_id,lesson_id,period_no FROM kg_device_selection WHERE device_id=?",
                         (device,)).fetchone()
        return (row[0], row[1:]) if row else (None, web_key)

    @staticmethod
    def recording_student(db, device_id, guardian_id):
        pending = db.execute("SELECT student_id FROM kg_device_selection WHERE device_id=?", (device_id,)).fetchone()
        if pending:
            return pending[0]
        active = device_session(db, device_id, guardian_id)
        if active:
            return active["student_id"]
        students = guardian_students(db, guardian_id)
        return students[0]["student_id"] if len(students) == 1 else None

    def begin_single(self, db, device_id, guardian_id, payload):
        run = required_string(payload, "run_id")
        qid = required_string(payload, "qid")
        if qid not in review.tutor._qindex:
            raise ApiError(404, "Question not found")
        student = self.recording_student(db, device_id, guardian_id)
        if not student:
            raise ApiError(409, "Select a student first")
        require_student(db, guardian_id, student)
        old = db.execute("SELECT device_id,qid,student_id FROM kg_single_review WHERE run_id=?", (run,)).fetchone()
        if old:
            if old != (device_id, qid, student):
                raise ApiError(409, "Single review already bound")
            return {"recording": True}
        db.execute("INSERT INTO kg_single_review VALUES (?,?,?,?,?)", (run, student, device_id, qid, now_ms()))
        return {"recording": True}

    def finish_single(self, db, device_id, guardian_id, payload):
        run = required_string(payload, "run_id")
        text = payload["text"]
        if not isinstance(text, str) or len(text) > 2000:
            raise ApiError(400, "Invalid answer text")
        row = db.execute("""SELECT student_id,qid,started_at FROM kg_single_review
                            WHERE run_id=? AND device_id=?""", (run,device_id)).fetchone()
        if not row:
            raise ApiError(404, "Single review not found")
        student, qid, started = row
        require_student(db, guardian_id, student)
        sid = "single:" + run
        # Only the authenticated device bridge forwards a final grade from 8092.
        first = payload.get("first_answer", "")
        if not isinstance(first, str) or len(first) > 2000:
            raise ApiError(400, "Invalid first answer")
        digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        old = db.execute("""SELECT r.mapping_version,c.request_digest FROM kg_review_record r
                            LEFT JOIN kg_review_receipt c USING(attempt_id) WHERE attempt_id=?""", (sid,)).fetchone()
        if old is not None:
            if old[1] and old[1] != digest:
                raise ApiError(409, "Conflicting answer")
            return {"knowledge_status": "mapped" if old[0] else "unmapped"}
        if student != self.recording_student(db, device_id, guardian_id):
            raise ApiError(409, "Student changed")
        q = review.tutor._qindex[qid]
        verdict = payload.get("verdict")
        if verdict is None and text.strip():
            verdict = review.tutor.evaluate_answer(q, text)
        if not text.strip() or verdict not in ("good", "weak", "wrong", "assisted", "partial", "fuzzy"):
            return {"knowledge_status": "unassessed"}
        verdict = {"weak": "wrong", "fuzzy": "partial"}.get(verdict, verdict)
        now = max(started, now_ms())
        lesson = q["_lesson"]
        db.execute("""INSERT INTO kg_review_session VALUES (?,?,?,?,?,'formal',?,?,'completed')""",
                   (sid,student,device_id,lesson.get("lesson_id") or lesson["id"],q["_period"]["period_no"],started,now))
        result = review.record(db, {"student_id":student,"session_id":sid}, sid, qid,
                               "correct" if verdict == "good" else "incorrect", now,
                               neutral=verdict in ("partial", "assisted"))
        receipt = dict(verdict=verdict, source="lesson" if run.startswith("lesson-") else "single",
                       first_answer=first or text, followup_answer=text if first else "")
        db.execute("INSERT INTO kg_review_receipt VALUES (?,?,?,?,?)",
                   (sid, sid, qid, digest, json.dumps(receipt, ensure_ascii=False)))
        return {"knowledge_status": result}

    def write_route(self, db, path):
        auth = self.headers.get("Authorization", "")
        if path in ("/device/single-start", "/device/single-answer"):
            device_id, guardian_id = authenticate(db, auth, "device")
            if path.endswith("start"):
                payload = self.payload(("run_id", "qid"))
                return 200, self.begin_single(db, device_id, guardian_id, payload)
            payload = self.payload(("run_id", "text"), ("verdict", "first_answer"))
            return 200, self.finish_single(db, device_id, guardian_id, payload)
        if path in ("/device/course","/device/pause"):
            device, guardian = authenticate(db, auth, "device")
            active = device_session(db,device,guardian)
            if path.endswith("/pause"):
                sid = required_string(self.payload(("session_id",)), "session_id")
                if not active or active["session_id"] != sid:
                    raise ApiError(409,"Session changed")
                course_plan.pause(db,active,now_ms())
                return 200, dict(paused=True)
            data = self.payload(("mode",), ("offer","session_id","attempt_id"))
            mode = required_string(data, "mode")
            if mode not in ("mixed","new","wrong","preview","restart_check","restart"):
                raise ApiError(400,"Unknown course mode")
            key, legacy = course_plan.local_selection(self.server.database)
            selected, key = self.device_selection(db, device, key)
            if selected:
                legacy = None
            if not key and mode!="wrong":
                return 200, dict(unselected=True)
            students = guardian_students(db,guardian,selected)
            if len(students)!=1:
                return 200, dict(say="请家长先为这台小伴选择一位同学。")
            if db.execute("SELECT count(*) FROM kg_device WHERE active=1").fetchone()[0]!=1:
                legacy = None
            if "offer" in data or mode in ("preview","restart_check","restart"):
                # Bind the invitation to the selected learner, lesson and exact progress.
                revision = db.execute("""SELECT s.session_id,s.status,c.turn_id
                    FROM kg_review_session s LEFT JOIN kg_review_cursor c USING(session_id)
                    WHERE s.device_id=? AND s.student_id=? AND s.lesson_id=? AND s.period_no=?
                    AND s.mode='formal' AND s.session_id NOT LIKE 'single:%'
                    ORDER BY s.rowid DESC LIMIT 1""",(device,students[0]["student_id"],*key)).fetchone()
                offer = "course:"+sha256(json.dumps([device,students[0]["student_id"],key,
                    list(revision) if revision else None,active and active["session_id"]]).encode()).hexdigest()
                if mode=="restart_check":
                    if "session_id" in data and (not revision or revision[0]!=data['session_id']
                            or revision[2]!=data.get("attempt_id") or revision[1]!='active'):
                        return 200,dict(say="当前练习和选课不同，进度没变。请先暂停，再选择要复习的课。")
                    if data.get("offer",offer)!=offer:
                        return 200,dict(say="选课或进度变了，请重新说开始复习。")
                    title=review.tutor.find_lesson(key[0])
                    if not title:
                        return 200,dict(say="请先在网页上选择课时。")
                    out = dict(offer=offer,say=f"要从《{title['title']}》第一题重新练吗？以前的成绩会保留。说确认重来，或者取消。")
                    return 200,review.prefetch(out, self.server.periods.get(key, ()))
                if mode=="preview":
                    out = course_plan.begin(db,self.server.periods,device,students[0]["student_id"],
                                            key,legacy,active,mode,now_ms())
                    if out.get("invite"):
                        out["offer"] = offer
                    return 200,out
                if data.get("offer") != offer:
                    return 200, dict(say="选课变了，请重新说开始复习。")
            return 200, course_plan.begin(db,self.server.periods,device,students[0]["student_id"],
                                         key,legacy,active,mode,now_ms())
        if path == "/device/daily":
            device, guardian = authenticate(db, auth, "device")
            payload = self.payload(("action",), ("offer",))
            action = payload["action"]
            if action not in ("preview","start"):
                raise ApiError(400, "Unknown daily action")
            web_key, _ = course_plan.local_selection(self.server.database)
            selected, key = self.device_selection(db, device, web_key)
            book = curriculum_book.of(key[0]) if key else None
            active = device_session(db, device, guardian)
            previous = None
            if active and not matches_selection(db, active, selected, key):
                if not automatic(active):
                    return 200, dict(say="请先结束上次复习，再开始今日复习。")
                previous, active = active, None
            if active:
                resume_key = "resume-" + active["session_id"]
                if action == "start" and payload.get("offer") == resume_key:
                    return 200, review.current(db, active, self.server.periods)
                if "offer" in payload:
                    return 200, dict(say="复习进度变了，请重新说开始复习。")
                if active["lesson_id"]=="daily" and action=="start":
                    return 200, review.current(db, active, self.server.periods)
                resume = "开始今日复习" if active["lesson_id"]=="daily" else "开始复习"
                out = dict(say=f"还有一轮复习没有结束。说{resume}，可以继续。也可以说结束上次复习。",
                           offer=resume_key, invite="上次还有题没练完，要接着练吗？", resume=True)
                return 200, review.prefetch(out, *review.saved_queue(db, active["session_id"]))
            students = guardian_students(db, guardian, selected)
            if len(students)!=1:
                return 200, dict(say="请家长先为这台小伴选择一位同学。")
            student = students[0]["student_id"]
            course_plan.setup(db)
            paused = db.execute("""SELECT s.session_id FROM kg_review_session s
                JOIN kg_bookmark b USING(session_id) WHERE device_id=? AND student_id=?
                AND lesson_id='daily' AND paused=1 ORDER BY s.rowid DESC""", (device, student))
            sid = next((sid for sid, in paused if daily_matches(db, sid, book)), None)
            if sid:
                if action=="preview":
                    out = dict(offer="resume-"+sid,resume=True,
                               invite="上次的今日复习还没做完，要继续吗？",say="说开始今日复习，接着练上次的题。")
                    return 200, review.prefetch(out, *review.saved_queue(db, sid))
                if payload.get("offer","resume-"+sid)!="resume-"+sid:
                    return 200, dict(say="复习进度变了，请重新说开始今日复习。")
                if previous:
                    course_plan.pause(db, previous, now_ms())
                db.execute("UPDATE kg_review_session SET status='active',ended_at=NULL WHERE session_id=?",(sid,))
                db.execute("UPDATE kg_bookmark SET paused=0 WHERE session_id=?",(sid,))
                return 200, review.current(db,device_session(db,device,guardian,sid),self.server.periods)
            plan = memory_plan.plan(db,student,now_ms(),review.tutor._qindex,book)
            queue = plan["queue"]
            if not queue:
                message = ("暂时没有到期的题，今天可以先学新内容。" if plan["items"]
                           else "先选一课练一练，有了答题记录，我就能安排复习了。")
                return 200, dict(say=message)
            intro = f"这轮练{len(queue)}道题。"
            offer = sha256(json.dumps([device, student, queue]).encode()).hexdigest()
            if action=="preview":
                titles = "、".join(x["title"] for x in plan["items"] if x["qid"] in queue)
                subjects = "、".join(dict.fromkeys(x["subject"] for x in plan["items"] if x["qid"] in queue))
                out = dict(say=intro+"要复习"+titles+"。准备好了就说开始今日复习。",
                           offer=offer, count=len(queue), due=plan["due_count"],
                           invite=f"今天的{subjects}有{len(queue)}道题可以复习。现在开始吗？")
                return 200, review.prefetch(out, queue)
            if "offer" in payload and payload["offer"] != offer:
                return 200, dict(say="复习计划变了，问我今天复习什么，就能听到新计划。")
            if previous:
                course_plan.pause(db, previous, now_ms())
            sid = memory_plan.start(db,student,device,now_ms(),queue)
            out = review.current(db,device_session(db,device,guardian,sid),self.server.periods)
            out["say"] = intro + out["say"]
            return 200,out
        if path in ("/device/question", "/device/answer"):
            device_id, guardian_id = authenticate(db, auth, "device")
            fields = ("session_id",) if path.endswith("/question") else ("session_id","qid","attempt_id","text")
            payload = self.payload(fields)
            for key in fields:
                if key != "text":
                    required_string(payload, key)
            session = device_session(db, device_id, guardian_id, payload["session_id"])
            if session is None:
                raise ApiError(404, "Session not found")
            if automatic(session) and session["status"] == "active":
                web_key, _ = course_plan.local_selection(self.server.database)
                selected, key = self.device_selection(db, device_id, web_key)
                if not matches_selection(db, session, selected, key):
                    raise ApiError(409, "Student or course changed")
            if path.endswith("/question"):
                return 200, review.current(db, session, self.server.periods)
            if not isinstance(payload["text"], str) or len(payload["text"]) > 1000:
                raise ApiError(400, "Invalid answer text")
            return 200, review.submit(db, session, payload, self.server.periods, auth.partition(" ")[2], now_ms())
        if path == "/students":
            guardian_id, = authenticate(db, auth, "guardian")
            return 201, create_student(db, guardian_id, self.payload(("display_name",), ("grade",)))
        if path == "/selection":
            guardian_id, = authenticate(db, auth, "guardian")
            payload = self.payload(("student_id", "device_id", "lesson_id", "period_no"))
            return 201, queue_selection(db, guardian_id, payload, self.server.periods)
        if path in ("/device/start", "/device/cancel"):
            device_id, guardian_id = authenticate(db, auth, "device")
            if path == "/device/start":
                selection_id = required_string(self.payload(("selection_id",)), "selection_id")
                return 200, start_session(db, device_id, guardian_id, selection_id, self.server.periods)
            session_id = required_string(self.payload(("session_id",)), "session_id")
            session = device_session(db, device_id, guardian_id, session_id)
            if session is None:
                raise ApiError(404, "Session not found")
            if session["status"] == "active":
                db.execute("""UPDATE kg_review_session SET status='cancelled',ended_at=?
                              WHERE session_id=?""", (max(now_ms(), session["started_at"]), session_id))
                session["status"] = "cancelled"
            return 200, session
        raise ApiError(404, "Route not found")


class IdentityServer(ThreadingHTTPServer):
    def __init__(self, database, port):
        self.database = database
        self.periods = load_periods()
        review.tutor.load_kb()
        # Include every period offered by 8092, including authored grade-three Chinese.
        for lesson in review.tutor._lessons:
            for period in lesson["periods"]:
                key = lesson["lesson_id"],period["period_no"]
                self.periods.setdefault(key, tuple(q["qid"] for module in period["modules"]
                                                   for q in module["questions"]))
        with connect(database, readonly=True) as db:
            db.execute("SELECT guardian_id FROM kg_guardian LIMIT 1")
        super().__init__(("127.0.0.1", port), IdentityHandler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(5)
        return sock, address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("provision-guardian")
    commands.add_parser("provision-device").add_argument("guardian_id")
    commands.add_parser("serve").add_argument("--port", type=int, default=8096)
    args = parser.parse_args()
    if args.command == "serve":
        if not os.environ.get("XIAOBAN_CARDS"):
            review.tutor.CARD_DIR = str(args.database.resolve().parent / "cards")
        if not os.environ.get("XIAOBAN_PINYIN"):
            review.tutor.PINYIN_PATH = str(Path(__file__).with_name("pinyin_map.json"))
        with IdentityServer(args.database, args.port) as server:
            server.serve_forever()
    else:
        with connect(args.database) as db:
            result = provision(db, args.command.removeprefix("provision-"),
                               getattr(args, "guardian_id", None))
        print(json.dumps(result))


if __name__ == "__main__":
    main()
