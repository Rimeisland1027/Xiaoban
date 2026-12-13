# -*- coding: utf-8 -*-
"""Merge a staged question-audio cache into the live cache."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_question_audio import validate_wav, write_review_index  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--target", type=Path, default=Path("E:/CosyVoice3/CosyVoice3"))
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()

    src = args.source / "xiaoban_question_audio_v1"
    dst = args.target / "xiaoban_question_audio_v1"
    staged = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    manifest = json.loads((dst / "manifest.json").read_text(encoding="utf-8"))

    duplicates = set(staged).intersection(manifest)
    if duplicates and not args.replace:
        raise SystemExit(f"qids already present: {sorted(duplicates)[:5]} (use --replace)")

    copied = 0
    for qid, entry in staged.items():
        source = src / entry["file"]
        target = dst / entry["file"]
        if not source.is_file():
            raise SystemExit(f"missing staged WAV for {qid}: {source}")
        if not target.is_file() or target.stat().st_size != source.stat().st_size:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied += 1
        entry["duration"] = round(validate_wav(target), 3)

    manifest.update(staged)
    temporary = (dst / "manifest.json").with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(dst / "manifest.json")
    write_review_index(dst / "review_index.tsv", manifest)
    print(
        json.dumps(
            {
                "merged": len(staged),
                "copied_wavs": copied,
                "manifest_entries": len(manifest),
                "replaced": bool(duplicates),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
