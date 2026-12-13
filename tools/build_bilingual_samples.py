# -*- coding: utf-8 -*-
"""Generate the three bilingual-reference listening samples (voice spec v2).

Each sentence is synthesized twice for A/B listening: once with the pure-Chinese
speaker xiaoban_v1 (original Xiaoban) and once with xiaoban_bilingual_v1
(mixed reference). Audio + original text + hashes are written to an independent dir.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_question_audio import synth, write_wav, validate_wav, SAMPLE_RATE, LEAD_SILENCE  # noqa: E402
from question_bank import (  # noqa: E402
    SPEAKER_BILINGUAL,
    SPEAKER_ZH,
    cache_key,
    speaker_for,
    synthesis_text,
    version_for,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "docs/devlog/2026-12-05-bilingual-v2-samples"
CASES = [
    {
        "no": "01",
        "qid": "EN3S-U2-09-1",
        "label": "Good afternoon",
        "text": "下午见面时，老师对你说：“Good afternoon!” 你会用英语怎么回？",
    },
    {
        "no": "02",
        "qid": None,
        "label": "watermelon / sandwiches",
        "text": "野餐时，同学对你说：“Please put the watermelon next to the sandwiches.” 你会把西瓜放到哪儿？",
    },
    {
        "no": "03",
        "qid": None,
        "label": "information",
        "text": "参观图书馆前，老师说：“You can find more information about the animals in this book.” 想多了解这些动物，你该去哪里找？",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8095/tts")
    args = parser.parse_args()

    out = args.out.resolve()
    audio_dir = out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    cases = []
    for case in CASES:
        spoken = synthesis_text(case["text"])
        variants = {}
        for name, speaker in (("zh", SPEAKER_ZH), ("bilingual", SPEAKER_BILINGUAL)):
            pcm = synth(args.endpoint, spoken, speaker)
            path = audio_dir / f"{case['no']}-{name}.wav"
            write_wav(path, pcm)
            duration = validate_wav(path)
            variants[name] = {
                "file": f"audio/{path.name}",
                "speaker": speaker,
                "duration": round(duration, 3),
                "sha256": sha256_bytes(path.read_bytes()),
            }
            print(f"{case['no']} {name:9s} {duration:5.2f}s {path.name}", flush=True)
        record = {
            "no": case["no"],
            "qid": case["qid"],
            "label": case["label"],
            "original_text": case["text"],
            "synthesis_text": spoken,
            "variants": variants,
        }
        if case["qid"]:
            version = version_for(spoken)
            record["expected_cache_version"] = version
            record["expected_speaker"] = speaker_for(spoken)
            record["expected_cache_key"] = cache_key(version, spoken)
        cases.append(record)

    samples = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "endpoint": args.endpoint,
        "synthesis_mode": "zh_zero_shot",
        "speed": "default",
        "sample_rate": SAMPLE_RATE,
        "channels": 1,
        "format": "pcm_s16le",
        "lead_silence_ms": int(LEAD_SILENCE * 1000),
        "reference": {
            "zh": "E:/CosyVoice3/CosyVoice3/xiaoban_ref_clean.wav",
            "bilingual": "docs/devlog/2026-12-05-bilingual-reference/mixed-reference.wav",
            "bilingual_sha256": "e0af36a5671d2dab4a5dd93e3a4529764678a99fafffe51f5b7d3507b04ff57e",
        },
        "cases": cases,
    }
    (out / "samples.json").write_text(
        json.dumps(samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"out": str(out), "cases": len(cases)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
