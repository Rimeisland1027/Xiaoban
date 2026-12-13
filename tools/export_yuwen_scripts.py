# -*- coding: utf-8 -*-
"""Export the exact Chinese full-book TTS scripts and current cache coverage."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import wave
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION = "yuwen-full-cosyvoice-clean-v1"
EVIDENCE_LABEL = {
    "audio_evidence": "听读",
    "semantic_rubric": "理解表达",
    "human_artifact": "读写作品",
}


def synthesis_text(text: str) -> str:
    text = re.sub(r"\s*\n+\s*", "，", text.strip())
    text = re.sub(r"[ \t]+", " ", text).strip()
    return re.sub(r"，{2,}", "，", text)


def cache_key(text: str) -> str:
    return hashlib.sha256((VERSION + "\0" + text).encode("utf-8")).hexdigest()


def wav_duration(path: Path) -> str:
    try:
        with wave.open(str(path), "rb") as audio:
            if (
                audio.getnchannels() != 1
                or audio.getsampwidth() != 2
                or audio.getframerate() != 24000
            ):
                return ""
            return f"{audio.getnframes() / 24000:.2f}s"
    except Exception:
        return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--bank", type=Path, default=ROOT / "knowledge_base/source/yuwen_g3s/question_bank.json"
    )
    parser.add_argument(
        "--cache-root", type=Path, default=Path("E:/CosyVoice3/CosyVoice3")
    )
    parser.add_argument(
        "--tsv", type=Path, default=ROOT / "knowledge_base/source/yuwen_g3s/copy-list.tsv"
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        default=ROOT / "docs/design/yuwen-g3s-copy-list.md",
    )
    args = parser.parse_args()

    source_bytes = args.bank.read_bytes()
    source_sha = hashlib.sha256(source_bytes).hexdigest()
    package = json.loads(source_bytes.decode("utf-8"))
    questions = package["questions"]
    audio_dir = args.cache_root / "xiaoban_question_audio_v1/audio"
    manifest_path = audio_dir.parent / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.is_file()
        else {}
    )

    rows = []
    unique = {}
    unique_status = {}
    for question in questions:
        original = question["presentation"]["spoken_text"].strip()
        tts_text = synthesis_text(original)
        key = cache_key(tts_text)
        path = audio_dir / f"{key}.wav"
        exists = path.is_file()
        row = manifest.get(question["qid"]) if not exists else None
        if (
            row
            and row.get("original_spoken_text") == original
            and (audio_dir.parent / row.get("file", "")).is_file()
        ):
            path = audio_dir.parent / row["file"]
            exists = True
        unique[key] = tts_text
        unique_status[key] = unique_status.get(key, False) or exists
        rows.append(
            {
                "qid": question["qid"],
                "unit": int(question["unit_no"]),
                "location": question["textbook_location"],
                "objective": question["objective"],
                "task_type": question["task_type"],
                "evidence": EVIDENCE_LABEL[question["rubric"]["strategy"]],
                "spoken_text": " ".join(original.splitlines()),
                "status": "已生成" if exists else "待生成",
                "file": f"audio/{key}.wav" if exists else "",
                "duration": wav_duration(path) if exists else "",
            }
        )

    args.tsv.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "qid",
        "unit",
        "location",
        "objective",
        "task_type",
        "evidence",
        "status",
        "duration",
        "file",
        "spoken_text",
    ]
    lines = ["\t".join(columns)]
    for row in rows:
        lines.append("\t".join(str(row[column]).replace("\t", " ") for column in columns))
    args.tsv.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")

    generated = sum(row["status"] == "已生成" for row in rows)
    generated_unique = sum(unique_status.get(key, False) for key in unique)
    grouped: dict[int, list[dict]] = OrderedDict((unit, []) for unit in range(1, 9))
    for row in rows:
        grouped[row["unit"]].append(row)

    parts = [
        "# 语文三年级上册全册播报文案清单",
        "",
        f"- 源清单：`{args.bank}`",
        f"- 源文件 SHA-256：`{source_sha}`",
        f"- 更新时间：{datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')}",
        f"- 总条目：{len(rows)}",
        f"- 去重后播报文案：{len(unique)}",
        f"- 已有音频文案：{generated_unique}/{len(unique)}",
        f"- 已有音频题目：{generated}/{len(rows)}",
        "- 表中“播报文案”为原播报文案；生成时只把换行处理成自然停顿，不改变文字。",
        "",
    ]
    for unit, unit_rows in grouped.items():
        parts.extend(
            [
                f"## 第 {unit} 单元",
                "",
                f"共 {len(unit_rows)} 条；已生成 {sum(row['status'] == '已生成' for row in unit_rows)} 条。",
                "",
            ]
        )
        for row in unit_rows:
            parts.append(f"### {row['qid']} · {row['task_type']} · {row['status']}")
            parts.append("")
            parts.append(f"- 教材位置：{row['location']}")
            parts.append(f"- 练习内容：{row['objective']}（{row['evidence']}）")
            parts.append(f"- 播报文案：{row['spoken_text']}")
            if row["file"]:
                parts.append(f"- 音频：`{row['file']}` · {row['duration']}")
            parts.append("")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text("\n".join(parts) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "questions": len(rows),
                "unique_scripts": len(unique),
                "generated_unique": generated_unique,
                "pending_unique": len(unique) - generated_unique,
                "generated_questions": generated,
                "pending_questions": len(rows) - generated,
                "tsv": str(args.tsv),
                "markdown": str(args.markdown),
                "source_sha256": source_sha,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
