# -*- coding: utf-8 -*-
"""Build pre-stored system prompt audio (wake / review_start / goodbye) via 8095 v2."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_question_audio import synth, write_wav, validate_wav, SAMPLE_RATE, LEAD_SILENCE  # noqa: E402
from question_bank import SPEAKER_ZH  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = Path("E:/CosyVoice3/CosyVoice3/xiaoban_system_audio_v1")
VERSION = "xiaoban-system-prompts-v1"
SPEAKER = SPEAKER_ZH

PHRASES = {
    "wake": [
        "你说。",
        "在呢，小伴在。",
        "嗯，我在，你说吧。",
        "来啦，我听着呢。",
        "小伴在呢，怎么啦？",
        "我在呀，你慢慢说。",
    ],
    "review_start": [
        "好呀，我们开始复习吧。",
        "来吧，一起看看今天学的内容。",
        "那我们开始啦，一道一道来。",
        "好，收收心，我们准备复习。",
        "行，我们开始复习，先看第一题。",
        "好呀，小伴陪你复习今天的内容。",
    ],
    "goodbye": [
        "我先休息啦。",
        "那我先休息啦，需要我再叫我。",
        "好，我先歇一会儿，下次见。",
        "不聊啦，我先休息，记得叫我哦。",
        "那我先退下啦，小伴随时都在。",
        "好，先到这儿，我去休息啦。",
        "嗯，我先休息，回头见。",
    ],
}

LABELS = {"wake": "呼叫小伴后回应词", "review_start": "开始复习引导词", "goodbye": "结束词"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8095/tts")
    args = parser.parse_args()

    out = args.out.resolve()
    audio_dir = out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    categories = {}
    total = 0
    generated = 0
    reused = 0
    for kind, texts in PHRASES.items():
        items = []
        for text in texts:
            key = hashlib.sha256((VERSION + "\0" + text).encode("utf-8")).hexdigest()
            path = audio_dir / (key + ".wav")
            if path.is_file():
                try:
                    duration = validate_wav(path)
                    reused += 1
                except Exception:
                    path.unlink()
                    duration = None
            else:
                duration = None
            if duration is None:
                pcm = synth(args.endpoint, text, SPEAKER)
                write_wav(path, pcm)
                duration = validate_wav(path)
                generated += 1
            items.append({
                "text": text,
                "file": "audio/" + path.name,
                "duration": round(duration, 3),
                "sha256": key,
            })
            total += 1
            print(kind, "%.2fs" % duration, text, flush=True)
        categories[kind] = items

    manifest = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": VERSION,
        "speaker": SPEAKER,
        "synthesis_mode": "zh_zero_shot",
        "speed": "default",
        "sample_rate": SAMPLE_RATE,
        "channels": 1,
        "format": "pcm_s16le",
        "lead_silence_ms": int(LEAD_SILENCE * 1000),
        "categories": categories,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = []
    for kind, items in categories.items():
        rows.append('<section class="group"><h2>' + LABELS[kind] + '</h2>')
        for item in items:
            rows.append(
                '<article class="row"><div class="text">' + item["text"] + '</div>'
                '<audio controls preload="none" src="' + item["file"] + '"></audio>'
                '<div class="meta">' + ("%.2f" % item["duration"]) + ' 秒 · ' + item["file"] + '</div></article>'
            )
        rows.append('</section>')
    page = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>小伴系统提示音试听</title>'
            '<style>body{margin:0;background:#f4f0e5;color:#163e32;font:16px/1.6 "Microsoft YaHei",sans-serif}'
            'main{max-width:900px;margin:auto;padding:20px}.group{background:#fffdf7;border:1px solid #c9c3b5;border-radius:8px;padding:16px;margin:16px 0}'
            'h2{margin:0 0 10px;font-size:18px}.row{border-top:1px solid #e3ded2;padding:10px 0}.text{font-size:17px;margin-bottom:6px}'
            'audio{width:100%}.meta{font-size:12px;color:#52665d}</style></head><body><main>'
            '<h1>小伴系统提示音（' + str(total) + ' 条）</h1>' + ''.join(rows) + '</main></body></html>')
    (out / "review.html").write_text(page, encoding="utf-8")

    summary = {
        "out": str(out),
        "total": total,
        "generated": generated,
        "reused": reused,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
        "categories": {kind: len(items) for kind, items in categories.items()},
        "manifest": str(out / "manifest.json"),
        "review": str(out / "review.html"),
    }
    (ROOT / "docs/devlog/2026-12-05-system-prompts/build-report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
