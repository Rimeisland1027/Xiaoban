# -*- coding: utf-8 -*-
"""
把单元题库导入现有 tutor.db（knowledge_points 表），供小伴复习引擎直接使用。
- 默认目标：../legacy/tutor-engine/tutor.db（可用环境变量 XIAOBAN_TUTOR_DB 指定，与 tutor_engine 一致）
- 导入前自动备份；可重复运行（先清除同前缀旧条目再插入，幂等）
- 每题映射为一条 knowledge_points：subject/level=tutor_level(1识记/2理解/3应用)
用法：
    python import_to_tutor.py                 # 默认导入语文第一单元到 ../legacy/tutor-engine/tutor.db
    python import_to_tutor.py --json yingyu_pep_g3s_unit1.json --subject 英语 --prefix 三上英语U1·
    XIAOBAN_TUTOR_DB=/path/to/test.db python import_to_tutor.py   # 导入到指定库
"""
import argparse
import io
import json
import os
import shutil
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(os.path.dirname(HERE), "legacy", "tutor-engine", "tutor.db")


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    parser = argparse.ArgumentParser(description="导入单元题库到 tutor.db")
    parser.add_argument("--json", default="yuwen_g3s_unit1.json", help="题库 JSON 文件名或路径")
    parser.add_argument("--subject", default="语文", help="学科名")
    parser.add_argument("--prefix", default="三上U1·", help="知识点标题前缀（幂等清除用）")
    args = parser.parse_args()
    prefix = args.prefix
    db_path = os.environ.get("XIAOBAN_TUTOR_DB", DEFAULT_DB)
    json_path = args.json if os.path.isabs(args.json) else os.path.join(HERE, args.json)
    data = json.load(open(json_path, encoding="utf-8"))
    unit = data["unit"]

    rows = []
    for l in unit["lessons"]:
        for p in l["periods"]:
            for m in p["modules"]:
                for q in m["questions"]:
                    stem = q["stem"]
                    if q.get("options"):
                        stem += "\n" + "\n".join(f"{k}. {v}" for k, v in q["options"].items())
                    accept = [a.replace(",", "，") for a in q["accept"]]
                    title = f"{prefix}{l['title']}·{m['name']}·D{q['difficulty']}"
                    expl = q["explanation"]
                    if q.get("hint"):
                        expl += "（提示：" + q["hint"] + "）"
                    rows.append((args.subject, q["tutor_level"], title, stem,
                                 ",".join(accept), expl))

    if not os.path.exists(db_path):
        print("目标库不存在，将新建:", db_path)
    else:
        bak = db_path + f".bak-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(db_path, bak)
        print("已备份:", bak)

    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS knowledge_points (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, level INTEGER, title TEXT,
        question TEXT, answers TEXT, explanation TEXT)""")
    c.execute("DELETE FROM knowledge_points WHERE title LIKE ?", (prefix + "%",))
    c.executemany("INSERT INTO knowledge_points(subject,level,title,question,answers,explanation) "
                  "VALUES (?,?,?,?,?,?)", rows)
    conn.commit()
    total = c.execute("SELECT COUNT(*) FROM knowledge_points").fetchone()[0]
    subj_n = c.execute("SELECT COUNT(*) FROM knowledge_points WHERE subject=?",
                       (args.subject,)).fetchone()[0]
    conn.close()
    print(f"导入 {len(rows)} 题（{unit['stats']['modules']} 个知识模块）。"
          f"库内现有知识点 {total} 条，其中{args.subject} {subj_n} 条。")


if __name__ == "__main__":
    main()