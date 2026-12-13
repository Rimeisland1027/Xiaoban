# -*- coding: utf-8 -*-
"""ASR-check the bilingual listening samples: missing words, repetition, language mixing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import sherpa_onnx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_audio_transcript import (  # noqa: E402
    FOREIGN,
    MODEL,
    TOKENS,
    duplicates,
    english_words,
    load_audio,
    missing_english,
    overlap,
)
from difflib import SequenceMatcher  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path,
                        default=Path(__file__).resolve().parents[1] /
                        "docs/devlog/2026-12-05-bilingual-v2-samples/samples.json")
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()

    root = args.samples.resolve().parent
    samples = json.loads(args.samples.read_text(encoding="utf-8"))
    recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(MODEL), tokens=str(TOKENS), num_threads=2, use_itn=False, language="auto"
    )

    results = []
    for case in samples["cases"]:
        expected = case["synthesis_text"]
        for name, variant in case["variants"].items():
            stream = recognizer.create_stream()
            stream.accept_waveform(16000, load_audio(root / variant["file"]))
            recognizer.decode_stream(stream)
            heard = stream.result.text.strip()
            from check_audio_transcript import normalize
            ratio = round(
                SequenceMatcher(None, normalize(expected), normalize(heard), autojunk=False).ratio(),
                3,
            )
            missing = missing_english(expected, heard)
            repeat = duplicates(expected, heard)
            foreign = bool(FOREIGN.search(heard))
            lang_leak = bool(english_words(expected)) and not english_words(heard)
            result = {
                "no": case["no"],
                "qid": case["qid"],
                "label": case["label"],
                "variant": name,
                "speaker": variant["speaker"],
                "file": variant["file"],
                "expected": expected,
                "heard": heard,
                "overlap": overlap(expected, heard),
                "ordered_match": ratio,
                "missing_en": missing,
                "duplicates": repeat,
                "foreign_script": foreign,
                "language_leak": lang_leak,
                "needs_listen": bool(ratio < 0.75 or missing or repeat or foreign or lang_leak),
            }
            results.append(result)
            print(f"{case['no']} {name:9s} overlap={result['overlap']} heard={heard}", flush=True)

    flagged = [item for item in results if item["needs_listen"]]
    report = {
        "samples": str(args.samples),
        "checked": len(results),
        "needs_listen_count": len(flagged),
        "results": results,
    }
    out = args.report or (root / "asr-report.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checked": len(results), "needs_listen": len(flagged), "report": str(out)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
