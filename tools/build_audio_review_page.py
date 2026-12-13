# -*- coding: utf-8 -*-
"""Build a local review page for every cached question audio in the manifest."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from question_bank import load_questions  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "knowledge_base"
DEFAULT_BANKS = [
    ROOT / "knowledge_base/source/yuwen_g3s/question_bank.json",
    KB / "shuxue_rj_g3s_full.json",
    KB / "yingyu_pep_g3s_full.json",
]
SUBJECT_ORDER = {"语文": 0, "数学": 1, "英语": 2}

PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>小伴题库语音检查</title>
<style>
:root{--paper:#f4f0e5;--ink:#163e32;--line:#c9c3b5;--accent:#2e7357}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 "Microsoft YaHei",sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--paper);border-bottom:2px solid var(--ink);padding:18px max(18px,4vw)}
h1{font-size:24px;margin:0 0 12px}form{display:flex;gap:10px;flex-wrap:wrap}
input,select{min-height:42px;border:1px solid var(--line);background:#fffdf7;color:var(--ink);padding:8px 12px;border-radius:5px}
input{flex:1;min-width:220px}main{max-width:1100px;margin:auto;padding:20px max(18px,4vw) 60px}
.row{background:#fffdf7;border-top:1px solid var(--line);padding:16px 4px;display:grid;grid-template-columns:minmax(0,1fr) minmax(250px,38%);gap:20px}
.row h2{font-size:17px;margin:0 0 6px}.meta,.text{overflow-wrap:anywhere}.meta{font-size:13px;color:#52665d}
.text{margin:8px 0}audio{width:100%}code{font:12px ui-monospace,monospace}.empty{padding:50px;text-align:center}
.count{font-size:13px;color:#52665d;margin-top:8px}
@media(max-width:760px){.row{grid-template-columns:1fr}}
</style></head><body>
<header><h1>小伴题库语音检查</h1>
<form><input id="q" type="search" placeholder="搜索题号、题干、朗读文本、学科">
<select id="s"><option value="">全部学科</option>__SUBJECTS__</select>
<select id="v"><option value="">全部版本</option>__VERSIONS__</select></form>
<div class="count" id="count"></div></header>
<main id="rows">__ROWS__</main>
<script>
const q=document.querySelector('#q'),s=document.querySelector('#s'),v=document.querySelector('#v');
const rows=[...document.querySelectorAll('.row')];
function apply(){const t=q.value.trim().toLowerCase();let n=0;
for(const r of rows){const ok=(!t||r.dataset.search.includes(t))&&(!s.value||r.dataset.subject===s.value)&&(!v.value||r.dataset.version===v.value);
r.style.display=ok?'':'none';if(ok)n++;}
document.querySelector('#count').textContent='共 '+n+' 条';}
q.addEventListener('input',apply);s.addEventListener('change',apply);v.addEventListener('change',apply);apply();
</script></body></html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", type=Path, action="append", default=None)
    parser.add_argument("--cache-root", type=Path, default=Path("E:/CosyVoice3/CosyVoice3"))
    parser.add_argument("--transcript-report", type=Path)
    args = parser.parse_args()

    cache = args.cache_root / "xiaoban_question_audio_v1"
    manifest = json.loads((cache / "manifest.json").read_text(encoding="utf-8"))
    checks = {}
    if args.transcript_report:
        checks = {row["qid"]: row for row in json.loads(
            args.transcript_report.read_text(encoding="utf-8"))["results"]}
    banks = args.bank or DEFAULT_BANKS

    meta = {}
    for bank in banks:
        for question in load_questions(bank):
            meta[question["qid"]] = question

    subjects, versions = [], []
    rows = []
    for qid in sorted(
        manifest,
        key=lambda key: (
            SUBJECT_ORDER.get(manifest[key].get("subject", ""), 9),
            key,
        ),
    ):
        row = manifest[qid]
        info = meta.get(qid, {})
        subject = row.get("subject") or info.get("subject") or ""
        version = row.get("version") or ""
        if subject not in subjects:
            subjects.append(subject)
        if version not in versions:
            versions.append(version)
        search = " ".join([qid, subject, info.get("stem", ""), row.get("spoken_text", "")])
        check = checks.get(qid)
        annotation = ""
        if check and check["expected"] == row.get("spoken_text"):
            label = "优先试听" if check["needs_listen"] else "自动转写"
            search += " " + label + " " + check["heard"]
            annotation = f'<div class="meta">{label} · {html.escape(check["heard"] or "（空）")}</div>'
        rows.append(
            f'<article class="row" data-subject="{html.escape(subject, quote=True)}" '
            f'data-version="{html.escape(version, quote=True)}" '
            f'data-search="{html.escape(search.lower(), quote=True)}">'
            f'<div><h2>{html.escape(subject)} · {html.escape(qid)}</h2>'
            f'<div class="meta">{html.escape(row.get("type") or "")} · '
            f'{html.escape(version)}</div>'
            f'<div class="text">{html.escape(row.get("spoken_text") or "")}</div>{annotation}</div>'
            f'<div><audio preload="none" controls '
            f'src="{html.escape(row["file"], quote=True)}"></audio>'
            f'<div class="meta">{float(row.get("duration") or 0):.2f} 秒 · '
            f'{html.escape(row["file"])}</div></div></article>'
        )

    output = cache / "review.html"
    output.write_text(
        PAGE.replace(
            "__SUBJECTS__",
            "".join(f'<option value="{html.escape(s)}">{html.escape(s)}</option>' for s in subjects),
        )
        .replace(
            "__VERSIONS__",
            "".join(f'<option value="{html.escape(v)}">{html.escape(v)}</option>' for v in versions),
        )
        .replace("__ROWS__", "\n".join(rows)),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "rows": len(rows),
                "subjects": subjects,
                "versions": versions,
                "page": str(output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
