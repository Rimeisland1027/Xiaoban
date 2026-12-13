# -*- coding: utf-8 -*-
"""Validate the CosyVoice3 question cache across the integrated banks (voice spec v2)."""

from __future__ import annotations

import argparse
import json
import sys
import wave
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from question_bank import (  # noqa: E402
    BILINGUAL_VERSION,
    ZH_VERSION,
    cache_key,
    load_questions,
    speaker_for,
    synthesis_text,
    version_for,
)


ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "knowledge_base"
DEFAULT_BANKS = [
    ROOT / "knowledge_base/source/yuwen_g3s/question_bank.json",
    KB / "shuxue_rj_g3s_full.json",
    KB / "yingyu_pep_g3s_full.json",
]
EXPECTED_VERSIONS = {ZH_VERSION, BILINGUAL_VERSION}
# 服务端为每条音频固定补 120 ms 数字静音，正常不应再有例外题号。
EXCEPTION_QIDS = set()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", type=Path, action="append", default=None)
    parser.add_argument("--cache-root", type=Path, default=Path("E:/CosyVoice3/CosyVoice3"))
    args = parser.parse_args()

    cache = args.cache_root / "xiaoban_question_audio_v1"
    manifest_path = cache / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    banks = args.bank or DEFAULT_BANKS

    missing, bad_spoken, bad_files, bad_leading, bad_key = [], [], [], [], []
    bad_version, bad_speaker = [], []
    checked = 0
    by_subject = Counter()
    rows = []
    for bank in banks:
        for question in load_questions(bank):
            checked += 1
            qid = question["qid"]
            by_subject[question["subject"]] += 1
            row = manifest.get(qid)
            if not row:
                missing.append(qid)
                continue
            expected = question["spoken_text"]
            if row.get("original_spoken_text") != expected:
                bad_spoken.append(qid)
            spoken = row.get("spoken_text") or ""
            if spoken != synthesis_text(expected):
                bad_key.append(qid)
            if row.get("cache_key") != cache_key(row.get("version") or "", spoken):
                bad_key.append(qid)
            if row.get("version") not in EXPECTED_VERSIONS or version_for(spoken) != row.get("version"):
                bad_version.append(qid)
            if row.get("speaker") != speaker_for(spoken):
                bad_speaker.append(qid)
            path = cache / row["file"]
            if Path(row["file"]).name != f"{row.get('cache_key')}.wav":
                bad_key.append(qid)
            if not path.is_file():
                bad_files.append(qid)
                continue
            try:
                with wave.open(str(path), "rb") as audio:
                    if (
                        audio.getnchannels() != 1
                        or audio.getsampwidth() != 2
                        or audio.getframerate() != 24000
                        or audio.getnframes() <= 0
                    ):
                        raise ValueError
                    leading = audio.readframes(int(audio.getframerate() * 0.12))
                    if qid not in EXCEPTION_QIDS and leading and any(leading):
                        bad_leading.append(qid)
            except Exception:
                bad_files.append(qid)
            rows.append(row)

    report = {
        "manifest": str(manifest_path),
        "manifest_entries": len(manifest),
        "checked_questions": checked,
        "by_subject": dict(by_subject),
        "missing": missing,
        "spoken_mismatch": bad_spoken,
        "cache_key_mismatch": sorted(set(bad_key)),
        "bad_version": bad_version,
        "bad_speaker": bad_speaker,
        "bad_files": bad_files,
        "bad_leading_silence": bad_leading,
        "unique_files": len({row["file"] for row in rows}),
        "by_version": dict(Counter(row["version"] for row in rows)),
        "audio_dir": str(cache / "audio"),
        "review_index": str(cache / "review_index.tsv"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if missing or bad_spoken or bad_files or bad_leading or bad_key or bad_version or bad_speaker:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
