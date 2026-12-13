# -*- coding: utf-8 -*-
"""
小伴复习引擎（SQLite）
- 知识点三级分层（1 识记 / 2 理解 / 3 应用）
- 判分：正确 / 模糊 / 错误
- 艾宾浩斯间隔调度：[0,1,2,4,7,15,30] 天
- 口令：再说一遍 / 下一题 / 我不会
"""

import os
import re
import sqlite3
import time

DB_PATH = os.environ.get('XIAOBAN_TUTOR_DB',
                         os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tutor.db'))

INTERVALS = [0, 1, 2, 4, 7, 15, 30]   # 艾宾浩斯（天）

LEVEL_NAMES = {1: '识记', 2: '理解', 3: '应用'}
MASTERY_NAMES = {'good': '熟练', 'fuzzy': '模糊', 'weak': '薄弱'}

SEED = [
    # subject, level, title, question, answers(逗号分隔), explanation
    ('数学', 1, '多位数乘一位数', '12 乘以 3 等于多少？', '36,三十六', '12 乘 3，先把 10 乘 3 得 30，再把 2 乘 3 得 6，加起来是 36。'),
    ('数学', 1, '两位数加法', '27 加 35 等于多少？', '62,六十二', '27 加 35，先算 20 加 30 得 50，再算 7 加 5 得 12，合起来是 62。'),
    ('数学', 2, '正方形周长', '一个边长 5 厘米的正方形，周长是多少厘米？', '20,二十', '正方形四条边一样长，5 乘 4 等于 20 厘米。'),
    ('数学', 2, '分数入门', '一个苹果平均分给两个人，每人得到几分之几？', '1/2,二分之一,一半', '平均分成两份，每份就是二分之一。'),
    ('语文', 1, '静夜思接句', '《静夜思》里“床前明月光”的下一句是什么？', '疑是地上霜', '床前明月光，疑是地上霜。举头望明月，低头思故乡。'),
    ('语文', 1, '静夜思作者', '《静夜思》的作者是谁？', '李白', '《静夜思》是唐代诗人李白写的。'),
    ('语文', 2, '反义词', '“高”的反义词是什么？', '矮,低', '高的反义词是矮，比如个子高、个子矮。'),
    ('语文', 2, '古诗咏鹅', '《咏鹅》的第一句是什么？', '鹅鹅鹅,鹅,鹅鹅鹅曲项向天歌', '《咏鹅》：鹅鹅鹅，曲项向天歌。白毛浮绿水，红掌拨清波。'),
    ('英语', 1, '颜色单词', '黄色用英语怎么说？', 'yellow', '黄色是 yellow，比如 a yellow banana。'),
    ('英语', 1, '数字单词', '“三”用英语怎么说？', 'three', '三是 three，比如 three apples。'),
]


def _norm(text):
    if text is None:
        return ''
    t = str(text).strip().lower()
    t = re.sub(r'[\s，。、？！,.?!；;：:“”"\'‘’（）()]', '', t)
    return t


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(force=False):
    first = not os.path.exists(DB_PATH) or force
    conn = _connect()
    c = conn.cursor()
    c.executescript('''
    CREATE TABLE IF NOT EXISTS knowledge_points (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, level INTEGER, title TEXT,
        question TEXT, answers TEXT, explanation TEXT);
    CREATE TABLE IF NOT EXISTS students (
        id TEXT PRIMARY KEY, name TEXT, created_at REAL);
    CREATE TABLE IF NOT EXISTS mastery (
        student_id TEXT, kp_id INTEGER, mastery TEXT DEFAULT 'weak',
        interval_idx INTEGER DEFAULT 0, due_at REAL DEFAULT 0,
        correct INTEGER DEFAULT 0, wrong INTEGER DEFAULT 0,
        last_seen REAL DEFAULT 0,
        PRIMARY KEY (student_id, kp_id));
    CREATE TABLE IF NOT EXISTS sessions (
        student_id TEXT PRIMARY KEY, mode TEXT DEFAULT 'review',
        current_kp INTEGER, started_at REAL, asked INTEGER DEFAULT 0,
        correct INTEGER DEFAULT 0, skipped INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS answer_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, kp_id INTEGER, answer TEXT, verdict TEXT, at REAL);
    ''')
    if first or force:
        c.execute('DELETE FROM knowledge_points')
        c.executemany('INSERT INTO knowledge_points(subject,level,title,question,answers,explanation) '
                      'VALUES (?,?,?,?,?,?)', SEED)
    conn.commit()
    conn.close()


def _ensure_student(conn, sid):
    conn.execute('INSERT OR IGNORE INTO students(id,name,created_at) VALUES (?,?,?)',
                 (sid, '小朋友', time.time()))


def _due_kp(conn, sid, subject=None):
    now = time.time()
    sql = ('SELECT kp.* FROM knowledge_points kp '
           'LEFT JOIN mastery m ON m.kp_id = kp.id AND m.student_id = ? '
           'WHERE (m.due_at IS NULL OR m.due_at <= ?)')
    args = [sid, now]
    if subject:
        sql += ' AND kp.subject = ?'
        args.append(subject)
    sql += ' ORDER BY COALESCE(m.mastery, "weak"), kp.level, kp.id LIMIT 1'
    row = conn.execute(sql, args).fetchone()
    if row:
        return row
    # 没有到期的 -> 取最早到期的
    sql2 = sql.replace('(m.due_at IS NULL OR m.due_at <= ?)', '1=1')
    args2 = args[1:]
    sql2 += ' ORDER BY m.due_at LIMIT 1'
    return conn.execute(sql2, args2).fetchone()


def _format_question(kp, index):
    return ('第%d题（%s·%s）：%s' %
            (index, kp['subject'], LEVEL_NAMES.get(kp['level'], ''), kp['question']))


def start_review(student_id='default', subject=None):
    init_db()
    conn = _connect()
    _ensure_student(conn, student_id)
    kp = _due_kp(conn, student_id, subject)
    if not kp:
        conn.close()
        return {'ok': False, 'text': '知识点库还是空的，先让老师录入吧。'}
    conn.execute('INSERT OR REPLACE INTO sessions(student_id,mode,current_kp,started_at,asked,correct,skipped) '
                 'VALUES (?,?,?,?,?,?,?)', (student_id, 'review', kp['id'], time.time(), 0, 0, 0))
    conn.execute('INSERT OR IGNORE INTO mastery(student_id,kp_id,mastery,interval_idx,due_at) '
                 'VALUES (?,?,?,?,?)', (student_id, kp['id'], 'weak', 0, 0))
    conn.commit()
    conn.close()
    return {'ok': True, 'kp_id': kp['id'],
            'text': '开始复习啦。' + _format_question(kp, 1) + ' 想好了就说答案。'}


def current_question(student_id='default'):
    init_db()
    conn = _connect()
    s = conn.execute('SELECT * FROM sessions WHERE student_id=?', (student_id,)).fetchone()
    if not s or not s['current_kp']:
        conn.close()
        return None
    kp = conn.execute('SELECT * FROM knowledge_points WHERE id=?', (s['current_kp'],)).fetchone()
    conn.close()
    return kp


def repeat_question(student_id='default'):
    kp = current_question(student_id)
    if not kp:
        return {'ok': False, 'text': '现在没有正在做的题目，说“开始复习”就可以开始。'}
    return {'ok': True, 'text': '我再说一遍：' + kp['question']}


def dont_know(student_id='default'):
    kp = current_question(student_id)
    if not kp:
        return {'ok': False, 'text': '现在没有题目哦。'}
    conn = _connect()
    conn.execute('UPDATE mastery SET mastery=?, interval_idx=0, due_at=?, wrong=wrong+1, last_seen=? '
                 'WHERE student_id=? AND kp_id=?',
                 ('weak', time.time(), time.time(), student_id, kp['id']))
    conn.execute('INSERT INTO answer_log(student_id,kp_id,answer,verdict,at) VALUES (?,?,?,?,?)',
                 (student_id, kp['id'], '(不会)', 'weak', time.time()))
    conn.commit()
    conn.close()
    return {'ok': True, 'verdict': 'weak',
            'text': '没关系，我来讲：' + kp['explanation'] + ' 记住了我们下次再练。'}


def next_question(student_id='default', subject=None):
    init_db()
    conn = _connect()
    s = conn.execute('SELECT * FROM sessions WHERE student_id=?', (student_id,)).fetchone()
    if not s:
        conn.close()
        return start_review(student_id, subject)
    conn.execute('UPDATE sessions SET skipped=skipped+1 WHERE student_id=?', (student_id,))
    conn.commit()
    conn.close()
    return start_review(student_id, subject)


def submit_answer(answer, student_id='default'):
    init_db()
    kp = current_question(student_id)
    if not kp:
        return {'ok': False, 'text': '现在没有题目，说“开始复习”吧。'}
    norm = _norm(answer)
    answers = [_norm(a) for a in kp['answers'].split(',') if a.strip()]
    verdict = 'weak'
    if norm and any(a == norm or (len(a) >= 2 and a in norm) for a in answers):
        verdict = 'good'
    elif norm and any(a in norm or norm in a for a in answers):
        verdict = 'fuzzy'

    conn = _connect()
    m = conn.execute('SELECT * FROM mastery WHERE student_id=? AND kp_id=?',
                     (student_id, kp['id'])).fetchone()
    idx = (m['interval_idx'] if m else 0)
    correct = (m['correct'] if m else 0)
    wrong = (m['wrong'] if m else 0)
    if verdict == 'good':
        idx = min(idx + 1, len(INTERVALS) - 1)
        correct += 1
    elif verdict == 'fuzzy':
        idx = max(idx - 1, 0)
    else:
        idx = 0
        wrong += 1
    due = time.time() + INTERVALS[idx] * 86400
    conn.execute('INSERT OR REPLACE INTO mastery(student_id,kp_id,mastery,interval_idx,due_at,correct,wrong,last_seen) '
                 'VALUES (?,?,?,?,?,?,?,?)',
                 (student_id, kp['id'], {'good': 'good', 'fuzzy': 'fuzzy', 'weak': 'weak'}[verdict],
                  idx, due, correct, wrong, time.time()))
    conn.execute('INSERT INTO answer_log(student_id,kp_id,answer,verdict,at) VALUES (?,?,?,?,?)',
                 (student_id, kp['id'], answer, verdict, time.time()))
    if verdict == 'good':
        conn.execute('UPDATE sessions SET correct=correct+1, current_kp=NULL WHERE student_id=?', (student_id,))
    conn.commit()
    conn.close()

    if verdict == 'good':
        head = '对啦！' + kp['explanation']
    elif verdict == 'fuzzy':
        head = '有点接近。' + kp['explanation'] + ' 我们再记一次。'
    else:
        head = '这次没对。' + kp['explanation'] + ' 我记下来了，过一会儿再考你。'

    nxt = _advance(student_id)
    text = head + ((' ' + nxt) if nxt else ' 今天的复习到这儿，休息一下吧。')
    return {'ok': True, 'verdict': verdict, 'kp_id': kp['id'], 'text': text}


def _advance(student_id):
    conn = _connect()
    _ensure_student(conn, student_id)
    kp = _due_kp(conn, student_id)
    if not kp:
        conn.close()
        return ''
    s = conn.execute('SELECT * FROM sessions WHERE student_id=?', (student_id,)).fetchone()
    asked = (s['asked'] if s else 0) + 1
    conn.execute('INSERT OR REPLACE INTO sessions(student_id,mode,current_kp,started_at,asked,correct,skipped) '
                 'VALUES (?,?,?,?,?,?,?)',
                 (student_id, 'review', kp['id'], time.time(), asked,
                  (s['correct'] if s else 0), (s['skipped'] if s else 0)))
    conn.execute('INSERT OR IGNORE INTO mastery(student_id,kp_id,mastery,interval_idx,due_at) VALUES (?,?,?,?,?)',
                 (student_id, kp['id'], 'weak', 0, 0))
    conn.commit()
    conn.close()
    return _format_question(kp, asked)


def status(student_id='default'):
    init_db()
    conn = _connect()
    rows = conn.execute('SELECT m.mastery, COUNT(*) n FROM mastery m WHERE m.student_id=? GROUP BY m.mastery',
                        (student_id,)).fetchall()
    stats = {MASTERY_NAMES[r['mastery']]: r['n'] for r in rows}
    total = conn.execute('SELECT COUNT(*) c FROM knowledge_points').fetchone()['c']
    conn.close()
    parts = ['一共 %d 个知识点' % total]
    for name in ('熟练', '模糊', '薄弱'):
        parts.append('%s %d 个' % (name, stats.get(name, 0)))
    return {'ok': True, 'text': '当前情况：' + '，'.join(parts) + '。'}


if __name__ == '__main__':
    init_db()
    print(start_review()['text'])
    print(submit_answer('36')['text'])
    print(status()['text'])
