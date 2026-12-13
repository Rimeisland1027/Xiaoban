# -*- coding: utf-8 -*-
"""Spot-check cached question audio with the local SenseVoice recognizer (voice spec v2).

Flags missing words (漏读), unexpected repetitions (重复) and foreign-language audio
(串语种), and records overlap plus needs_listen for the review page.
"""

from __future__ import annotations

import argparse
import json
import re
import wave
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import sherpa_onnx


MODEL = Path("E:/xiaoban-dev/models/sherpa-sense-voice/model.int8.onnx")
TOKENS = Path("E:/xiaoban-dev/models/sherpa-sense-voice/tokens.txt")
PUNCT = re.compile(r"[\s，。！？、；：,.!?;:…—–·'\"“”‘’()（）\[\]【】]")
EN_WORD = re.compile(r"[A-Za-z]+")
FOREIGN = re.compile(r"[\u3040-\u30ff\uac00-\ud7af\u0400-\u04ff]")
TOKEN = re.compile(r"[A-Za-z]+|[\u4e00-\u9fff]")


def normalize(text: str) -> str:
    return PUNCT.sub("", text or "").lower()


def load_audio(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError(f"unexpected WAV layout: {path}")
        rate = source.getframerate()
        data = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
    samples = data.astype("float32") / 32768.0
    if rate != 16000:
        count = int(round(len(samples) * 16000 / rate))
        samples = np.interp(
            np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples
        ).astype("float32")
    return samples


def overlap(expected: str, heard: str) -> float:
    expected, heard = normalize(expected), normalize(heard)
    if not expected:
        return 0.0
    pool = list(heard)
    hit = 0
    for char in expected:
        if char in pool:
            pool.remove(char)
            hit += 1
    return round(hit / len(expected), 3)


def english_words(text: str) -> list:
    return [word.lower() for word in EN_WORD.findall(text or "")]


def missing_english(expected: str, heard: str) -> list:
    pool = Counter(english_words(heard))
    missing = []
    for word in english_words(expected):
        if pool[word] > 0:
            pool[word] -= 1
        else:
            missing.append(word)
    return missing


def duplicates(expected: str, heard: str) -> list:
    issues = []
    expected_tokens = TOKEN.findall(normalize(expected))
    heard_tokens = TOKEN.findall(normalize(heard))
    expected_pairs = set(zip(expected_tokens, expected_tokens[1:]))
    for left, right in zip(heard_tokens, heard_tokens[1:]):
        if left == right and (left, right) not in expected_pairs:
            issue = f"repeat:{left}"
            if issue not in issues:
                issues.append(issue)
    words = english_words(heard)
    expected_words = english_words(expected)
    expected_grams = set(
        tuple(expected_words[i:i + 3]) for i in range(len(expected_words) - 2)
    )
    counts = Counter(tuple(words[i:i + 3]) for i in range(len(words) - 2))
    for gram, count in counts.items():
        if count > 1 and gram not in expected_grams:
            issues.append("repeat_phrase:" + " ".join(gram))
    return issues


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-root", type=Path, default=Path("E:/CosyVoice3/CosyVoice3"))
    parser.add_argument("--qid", action="append", default=None)
    parser.add_argument("--subject", action="append", default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--fail-on-listen", action="store_true")
    args = parser.parse_args()

    cache = args.cache_root / "xiaoban_question_audio_v1"
    manifest = json.loads((cache / "manifest.json").read_text(encoding="utf-8"))
    rows = list(manifest.items())
    if args.qid:
        wanted = set(args.qid)
        rows = [(qid, row) for qid, row in rows if qid in wanted]
    if args.subject:
        wanted_subjects = set(args.subject)
        rows = [(qid, row) for qid, row in rows if row.get("subject") in wanted_subjects]
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit("nothing selected")

    recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(MODEL), tokens=str(TOKENS), num_threads=2, use_itn=False, language="auto"
    )

    results = []
    for qid, row in rows:
        stream = recognizer.create_stream()
        stream.accept_waveform(16000, load_audio(cache / row["file"]))
        recognizer.decode_stream(stream)
        heard = stream.result.text.strip()
        expected = row["spoken_text"]
        ratio = round(
            SequenceMatcher(None, normalize(expected), normalize(heard), autojunk=False).ratio(),
            3,
        )
        missing = missing_english(expected, heard)
        repeat = duplicates(expected, heard)
        foreign = bool(FOREIGN.search(heard))
        lang_leak = bool(english_words(expected)) and not english_words(heard)
        too_long = len(normalize(heard)) > max(8, int(len(normalize(expected)) * 1.35))
        results.append(
            {
                "qid": qid,
                "subject": row.get("subject"),
                "version": row.get("version"),
                "speaker": row.get("speaker"),
                "file": row.get("file"),
                "expected": expected,
                "heard": heard,
                "overlap": overlap(expected, heard),
                "ordered_match": ratio,
                "missing_en": missing,
                "duplicates": repeat,
                "foreign_script": foreign,
                "language_leak": lang_leak,
                "too_long": too_long,
                "needs_listen": bool(
                    ratio < 0.75 or missing or repeat or foreign or lang_leak or too_long
                ),
            }
        )
        print(f"[{len(results)}/{len(rows)}] {qid} overlap={results[-1]['overlap']}", flush=True)

    scores = [item["overlap"] for item in results]
    by_subject = {}
    for item in results:
        by_subject.setdefault(item["subject"], []).append(item["overlap"])
    listen = [item for item in results if item["needs_listen"]]
    report = {
        "cache": str(cache),
        "checked": len(results),
        "mean_overlap": round(sum(scores) / len(scores), 3),
        "by_subject": {
            key: round(sum(values) / len(values), 3) for key, values in by_subject.items()
        },
        "needs_listen_count": len(listen),
        "needs_listen": [
            {key: item[key] for key in ("qid", "subject", "heard", "missing_en", "duplicates")}
            for item in listen
        ],
        "low": [item for item in results if item["overlap"] < 0.6],
        "results": results,
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        json.dumps(
            {
                "checked": report["checked"],
                "mean_overlap": report["mean_overlap"],
                "by_subject": report["by_subject"],
                "needs_listen_count": report["needs_listen_count"],
                "low": len(report["low"]),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if args.fail_on_listen and listen:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
