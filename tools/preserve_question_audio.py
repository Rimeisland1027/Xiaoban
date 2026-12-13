# -*- coding: utf-8 -*-
"""Reuse one previously approved WAV while replacing the rest of a cache."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import wave
from pathlib import Path

from build_question_audio import synthesis_text, write_review_index


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qid", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()

    package = json.loads(args.bank.read_text(encoding="utf-8"))
    question = next(
        (row for row in package["questions"] if row["qid"] == args.qid), None
    )
    if not question:
        raise ValueError(f"{args.qid} not found")
    original = question["presentation"]["spoken_text"].strip()
    spoken = synthesis_text(original)

    cache = args.cache_root / "xiaoban_question_audio_v1"
    manifest_path = cache / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    previous = manifest.get(args.qid)
    if previous:
        previous_file = cache / previous["file"]
        if previous_file.resolve() != args.source.resolve() and previous_file.is_file():
            if any(
                key != args.qid and row.get("file") == previous["file"]
                for key, row in manifest.items()
            ):
                raise ValueError("selected WAV is shared by another question")
            previous_file.unlink()

    target = cache / "audio" / args.source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.source, target)
    with wave.open(str(target), "rb") as audio:
        duration = audio.getnframes() / audio.getframerate()
    manifest[args.qid] = {
        "qid": args.qid,
        "subject": "语文",
        "type": question.get("task_type", ""),
        "raw_stem": question.get("prompt", ""),
        "original_spoken_text": original,
        "spoken_text": spoken,
        "segments": [{"text": spoken, "mode": "zh", "style": "sentence"}],
        "cache_key": args.source.stem,
        "file": f"audio/{args.source.name}",
        "duration": round(duration, 3),
        "sample_rate": 24000,
        "channels": 1,
        "format": "pcm_s16le",
        "reviewed": False,
        "version": args.version,
    }
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(manifest_path)
    write_review_index(cache / "review_index.tsv", manifest)
    print(
        json.dumps(
            {
                "qid": args.qid,
                "file": f"audio/{args.source.name}",
                "duration": round(duration, 3),
                "manifest_entries": len(manifest),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
