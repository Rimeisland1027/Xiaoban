"""Local, read-only web view of the knowledge store.

Everything stays on this machine: the server binds 127.0.0.1, opens the SQLite
file read-only and ships no external assets. It never writes to the database.

Usage:
    python -B server/knowledge_web.py --database <path> [--port 8097]
    python -B server/knowledge_web.py --demo [--port 8097]

``--demo`` builds a throwaway database from the pilot catalogue and one finished
lesson so the pages have something to show; the directory is deleted on exit.
"""
import argparse
from datetime import datetime
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from urllib.parse import unquote, urlsplit

import knowledge_mastery as mastery
import knowledge_store as store

LEVEL_NAMES = {
    "unassessed": "未评估",
    "weak": "薄弱",
    "consolidating": "巩固中",
    "proficient": "熟练",
    "high": "高水平",
}
STYLE = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; padding: 32px 24px 64px; font: 15px/1.6 "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
       color: #1f2430; background: #f6f7fb; }
main { max-width: 1080px; margin: 0 auto; }
h1 { margin: 0 0 4px; font-size: 24px; }
h2 { margin: 32px 0 12px; font-size: 17px; }
.sub { margin: 0 0 24px; color: #667085; font-size: 13px; }
.sub code { background: #e9ecf5; padding: 1px 6px; border-radius: 4px; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.card { background: #fff; border: 1px solid #e4e7ec; border-radius: 10px; padding: 14px 16px; }
.card .n { font-size: 22px; font-weight: 600; }
.card .l { color: #667085; font-size: 12px; }
table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #e4e7ec;
        border-radius: 10px; overflow: hidden; }
th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid #eef0f4; font-size: 14px; }
th { background: #f9fafc; color: #475467; font-weight: 600; font-size: 13px; }
tr:last-child td { border-bottom: none; }
a { color: #2f54eb; text-decoration: none; }
a:hover { text-decoration: underline; }
.bar { height: 6px; background: #eef0f4; border-radius: 3px; width: 130px; overflow: hidden; }
.bar i { display: block; height: 100%; background: #2f54eb; }
.tag { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px; background: #eef2ff; color: #3538cd; }
.tag.weak { background: #fff1f0; color: #b42318; }
.tag.consolidating { background: #fffaeb; color: #b54708; }
.tag.proficient { background: #ecfdf3; color: #027a48; }
.tag.high { background: #eef2ff; color: #3538cd; }
.muted { color: #98a2b3; }
.ok { color: #027a48; }
.bad { color: #b42318; }
.empty { background: #fff; border: 1px dashed #d0d5dd; border-radius: 10px; padding: 28px; color: #667085; }
"""


def esc(value):
    return html.escape("" if value is None else str(value))


def fmt_time(milliseconds):
    if not milliseconds:
        return "—"
    return datetime.fromtimestamp(milliseconds / 1000).strftime("%m-%d %H:%M")


def percent(score):
    return f"{score / 10000:.1f}%"


def page(title, body, subtitle=""):
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · 小伴</title><style>{STYLE}</style></head>
<body><main><h1>{esc(title)}</h1>
{f'<p class="sub">{subtitle}</p>' if subtitle else ''}
{body}</main></body></html>"""


def connect_readonly(path):
    return sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True, timeout=5)


def has_schema(db):
    row = db.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='kg_student'").fetchone()
    return bool(row[0])


def dashboard(db, database):
    stats = {
        "points": db.execute("SELECT count(*) FROM kg_point").fetchone()[0],
        "mappings": db.execute("SELECT count(*) FROM kg_mapping").fetchone()[0],
        "students": db.execute("SELECT count(*) FROM kg_student").fetchone()[0],
        "sessions": db.execute("SELECT count(*) FROM kg_review_session WHERE mode='formal'").fetchone()[0],
    }
    cards = "".join(
        f'<div class="card"><div class="n">{value}</div><div class="l">{label}</div></div>'
        for label, value in (("知识点", stats["points"]), ("题目映射", stats["mappings"]),
                             ("学生", stats["students"]), ("正式会话", stats["sessions"])))
    rows = db.execute("""
        SELECT s.student_id, s.display_name, s.grade, s.active,
               (SELECT count(*) FROM kg_user_knowledge k WHERE k.student_id=s.student_id),
               (SELECT count(*) FROM kg_review_record r WHERE r.student_id=s.student_id),
               (SELECT count(*) FROM kg_review_record r WHERE r.student_id=s.student_id AND r.result='correct'),
               (SELECT max(last_reviewed_at) FROM kg_user_knowledge k WHERE k.student_id=s.student_id)
        FROM kg_student s ORDER BY s.created_at, s.student_id""").fetchall()
    if rows:
        body = "".join(f"""
        <tr><td><a href="/student/{esc(row[0])}">{esc(row[1])}</a></td>
        <td>{esc(row[2] or "—")}</td><td>{row[3] and "在用" or "停用"}</td>
        <td>{row[4]}</td><td>{row[5]}</td>
        <td>{'%.0f%%' % (100 * row[6] / row[5]) if row[5] else "—"}</td>
        <td>{fmt_time(row[7])}</td></tr>""" for row in rows)
        table = f"""<table><thead><tr><th>学生</th><th>年级</th><th>状态</th>
        <th>已评知识点</th><th>答题</th><th>正确率</th><th>最近复习</th></tr></thead>
        <tbody>{body}</tbody></table>"""
    else:
        table = '<div class="empty">还没有学生。先用 knowledge_identity.py 发放家长/设备凭据并创建学生。</div>'
    return page("小伴知识图谱", f'<div class="cards">{cards}</div><h2>学生</h2>{table}'
                f'<p class="sub" style="margin-top:20px"><a href="/points">查看知识点目录 →</a></p>',
                f'只读本地视图 · 数据源 <code>{esc(database)}</code>')


def student_view(db, database, student_id):
    row = db.execute("SELECT student_id, display_name, grade, active, created_at FROM kg_student WHERE student_id=?",
                     (student_id,)).fetchone()
    if row is None:
        return None
    answers, correct = db.execute(
        "SELECT count(*), coalesce(sum(result='correct'),0) FROM kg_review_record WHERE student_id=?",
        (student_id,)).fetchone()
    assessed = db.execute("SELECT count(*) FROM kg_user_knowledge WHERE student_id=?", (student_id,)).fetchone()[0]
    mastery_rows = db.execute("""
        SELECT k.kp_id, p.title, p.subject, k.mastery_score, k.attempt_count, k.correct_count, k.last_reviewed_at
        FROM kg_user_knowledge k JOIN kg_point p USING(kp_id)
        WHERE k.student_id=? ORDER BY k.mastery_score DESC, p.title""", (student_id,)).fetchall()
    mastered = 0
    body = []
    for kp_id, title, subject, score, attempts, good, last in mastery_rows:
        level, proven = mastery.mastery_status(score, attempts)
        mastered += int(level in ("proficient", "high") and proven)
        body.append(f"""<tr><td><div>{esc(title)}</div><div class="muted" style="font-size:12px">{esc(kp_id)}</div></td>
        <td>{esc(subject)}</td>
        <td><div class="bar"><i style="width:{score / 10000:.1f}%"></i></div>
            <span class="muted" style="font-size:12px">{percent(score)}</span></td>
        <td><span class="tag {level}">{LEVEL_NAMES[level]}</span>
            {'' if proven or not attempts else '<span class="muted" style="font-size:12px">证据不足</span>'}</td>
        <td>{attempts} 次 / 对 {good}</td><td>{fmt_time(last)}</td></tr>""")
    mastery_table = (f"""<table><thead><tr><th>知识点</th><th>学科</th><th>掌握度</th>
        <th>等级</th><th>证据</th><th>最近复习</th></tr></thead><tbody>{''.join(body)}</tbody></table>"""
                     if body else '<div class="empty">这个学生还没有掌握度记录。</div>')
    records = db.execute("""SELECT r.occurred_at, r.qid, r.result, s.lesson_id, s.period_no
        FROM kg_review_record r JOIN kg_review_session s USING(session_id)
        WHERE r.student_id=? ORDER BY r.occurred_at DESC LIMIT 30""", (student_id,)).fetchall()
    record_rows = "".join(
        f"""<tr><td>{fmt_time(when)}</td><td>{esc(qid)}</td>
        <td class="{ 'ok' if result == 'correct' else 'bad' }">{'对' if result == 'correct' else '错'}</td>
        <td>{esc(lesson)} · 第 {period} 课时</td></tr>""" for when, qid, result, lesson, period in records)
    record_table = (f"""<table><thead><tr><th>时间</th><th>题号</th><th>判定</th><th>课时</th></tr></thead>
        <tbody>{record_rows}</tbody></table>""" if records else '<div class="empty">还没有答题记录。</div>')
    sessions = db.execute("""SELECT lesson_id, period_no, status, started_at, ended_at,
        (SELECT count(*) FROM kg_review_record r WHERE r.session_id=kg_review_session.session_id)
        FROM kg_review_session WHERE student_id=? ORDER BY started_at DESC LIMIT 20""",
                          (student_id,)).fetchall()
    status_names = {"active": "进行中", "completed": "已完成", "cancelled": "已取消"}
    session_rows = "".join(
        f"""<tr><td>{esc(lesson)} · 第 {period} 课时</td><td>{status_names.get(status, status)}</td>
        <td>{fmt_time(started)}</td><td>{fmt_time(ended)}</td><td>{count}</td></tr>"""
        for lesson, period, status, started, ended, count in sessions)
    session_table = (f"""<table><thead><tr><th>课时</th><th>状态</th><th>开始</th><th>结束</th><th>答题</th>
        </tr></thead><tbody>{session_rows}</tbody></table>""" if sessions else '<div class="empty">还没有复习会话。</div>')
    cards = "".join(
        f'<div class="card"><div class="n">{value}</div><div class="l">{label}</div></div>'
        for label, value in (("答题", answers), ("正确率", f"{100 * correct / answers:.0f}%" if answers else "—"),
                             ("已评知识点", assessed), ("熟练及以上", mastered)))
    head = (f'<p class="sub">{esc(row[2] or "年级未填")} · {row[3] and "在用" or "停用"} · '
            f'创建于 {fmt_time(row[4])} · <a href="/">返回学生列表</a></p>')
    return page(f"{row[1]} 的学习情况",
                f'{head}<div class="cards">{cards}</div><h2>知识点掌握</h2>{mastery_table}'
                f'<h2>最近答题</h2>{record_table}<h2>复习会话</h2>{session_table}',
                f'只读本地视图 · 数据源 <code>{esc(database)}</code>')


def points_view(db, database):
    rows = db.execute("""
        SELECT p.kp_id, p.title, p.subject, p.category, p.kind, p.summary, p.active,
               (SELECT count(*) FROM kg_mapping m WHERE m.kp_id=p.kp_id) AS mappings
        FROM kg_point p ORDER BY p.subject, p.category, p.title""").fetchall()
    if not rows:
        return page("知识点目录", '<div class="empty">还没有知识点目录。先运行 knowledge_catalog.py 导入。</div>',
                    f'只读本地视图 · 数据源 <code>{esc(database)}</code>')
    subjects = {"chinese": "语文", "math": "数学", "english": "英语"}
    body = "".join(f"""<tr><td><div>{esc(title)}</div>
        <div class="muted" style="font-size:12px">{esc(kp_id)}</div></td>
        <td>{subjects.get(subject, subject)}</td><td>{esc(category)}</td><td>{esc(kind)}</td>
        <td>{esc(summary)}</td><td>{mappings}</td><td>{'是' if active else '停用'}</td></tr>"""
                   for kp_id, title, subject, category, kind, summary, active, mappings in rows)
    return page("知识点目录", f"""<table><thead><tr><th>知识点</th><th>学科</th><th>分类</th><th>类型</th>
        <th>摘要</th><th>映射题数</th><th>在用</th></tr></thead><tbody>{body}</tbody></table>
        <p class="sub" style="margin-top:20px"><a href="/">← 返回学生列表</a></p>""",
                f'只读本地视图 · 数据源 <code>{esc(database)}</code>')


class ViewHandler(BaseHTTPRequestHandler):
    server_version = "xiaoban-kg-view"

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        database = self.server.database
        try:
            if not Path(database).exists():
                self.send_html(503, page("数据库不存在", f'<div class="empty">找不到 {esc(database)}。</div>'))
                return
            db = connect_readonly(database)
            try:
                if not has_schema(db):
                    self.send_html(503, page("数据库未迁移", '<div class="empty">这个库还没有知识图谱表，'
                                                                 '先运行 knowledge_store.py migrate。</div>'))
                    return
                if path in ("/", "/index.html"):
                    self.send_html(200, dashboard(db, database))
                elif path == "/points":
                    self.send_html(200, points_view(db, database))
                elif path.startswith("/student/"):
                    student_id = path.removeprefix("/student/").strip("/")
                    rendered = student_view(db, database, student_id)
                    if rendered is None:
                        self.send_html(404, page("找不到学生", '<div class="empty">这个学生不存在或已删除。'
                                                                 f'</div><p class="sub"><a href="/">返回</a></p>'))
                    else:
                        self.send_html(200, rendered)
                else:
                    self.send_html(404, page("页面不存在", '<div class="empty">没有这个地址。</div>'
                                                          '<p class="sub"><a href="/">返回</a></p>'))
            finally:
                db.close()
        except sqlite3.Error as exc:
            self.log_error("knowledge view failed: %s", exc)
            self.send_html(503, page("数据库忙", '<div class="empty">读取数据库失败，请稍后重试。</div>'))

    def send_html(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


class ViewServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, database, port):
        self.database = str(database)
        super().__init__(("127.0.0.1", port), ViewHandler)


def build_demo(directory, *, include_credentials=False):
    """Throwaway database: pilot catalogue, one student, one finished lesson."""
    import knowledge_catalog as catalog
    import knowledge_identity as identity
    import knowledge_review as review
    import xiaoban_service as tutor

    path = Path(directory) / "demo.db"
    path.touch()
    store.migrate(path)
    periods = catalog.load_periods()
    with store.connect(path) as db:
        catalog.publish(db, json.loads(catalog.PILOT.read_text(encoding="utf-8")), periods)
        tutor.CARD_DIR = str(Path(directory) / "cards")
        tutor.PINYIN_PATH = str(Path(__file__).with_name("pinyin_map.json"))
        tutor.load_kb()
        guardian = identity.provision(db, "guardian")
        device = identity.provision(db, "device", guardian["guardian_id"])
        with store.transaction(db):
            student = identity.create_student(db, guardian["guardian_id"],
                                              {"display_name": "小伴演示", "grade": "三年级"})
            if include_credentials:
                identity.create_student(db, guardian["guardian_id"], {"display_name": "演示空档案"})
            selection = identity.queue_selection(db, guardian["guardian_id"], {
                "student_id": student["student_id"], "device_id": device["device_id"],
                "lesson_id": "YW-G3S-U1-L01", "period_no": 1}, periods)
        with store.transaction(db):
            session = identity.start_session(db, device["device_id"], guardian["guardian_id"],
                                             selection["selection_id"], periods)
        session = identity.device_session(db, device["device_id"], guardian["guardian_id"],
                                          session["session_id"])
        with store.transaction(db):
            reply = review.current(db, session, periods)
        step = 0
        while not reply.get("done") and step < 120:
            step += 1
            question = tutor._qindex[reply["qid"]]
            readings = tutor.reading_items(question)
            answer = " ".join(item[0] for item in readings) if readings else question["answer"]
            if step % 4 == 0:
                answer = "我不会"
            payload = {key: reply[key] for key in ("session_id", "qid", "attempt_id")}
            payload["text"] = answer
            with store.transaction(db):
                reply = review.submit(db, session, payload, periods, device["token"],
                                      int(time.time() * 1000))
    info = {"student_id": student["student_id"], "student_name": student["display_name"]}
    if include_credentials:
        info["token"] = guardian["token"]
    return path, info


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--database", type=Path, help="knowledge SQLite file")
    source.add_argument("--demo", action="store_true", help="serve a seeded throwaway database")
    parser.add_argument("--port", type=int, default=8097)
    args = parser.parse_args()

    scratch = None
    if args.demo:
        scratch = tempfile.TemporaryDirectory(prefix="xiaoban-kg-view-")
        database, demo = build_demo(scratch.name)
        print(f"demo student: {demo['student_name']} ({demo['student_id']})", file=sys.stderr)
    else:
        database = args.database
    server = ViewServer(database, args.port)
    host, port = server.server_address[:2]
    print(f"knowledge view: http://{host}:{port}/  (database: {database})", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if scratch is not None:
            scratch.cleanup()


if __name__ == "__main__":
    main()
