# -*- coding: utf-8 -*-
"""Generate and merge CosyVoice3 WAV cache entries for a question bank (voice spec v2).

One whole-utterance zero-shot request per unique synthesis text, mode=zh, default
speed, 24 kHz mono pcm_s16le, server-provided 120 ms digital lead silence.
Pure Chinese uses speaker xiaoban_v1; English / zh-en mixed uses xiaoban_bilingual_v1.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
import wave
from collections import OrderedDict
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
DEFAULT_BANKS = [
    ROOT / "knowledge_base/source/yuwen_g3s/question_bank.json",
    ROOT / "knowledge_base/shuxue_rj_g3s_full.json",
    ROOT / "knowledge_base/yingyu_pep_g3s_full.json",
]
DEFAULT_CACHE_ROOT = Path("E:/CosyVoice3/CosyVoice3")
SAMPLE_RATE = 24000
LEAD_SILENCE = 0.12


def synth(endpoint: str, text: str, speaker: str, timeout: int = 180) -> bytes:
    body = json.dumps(
        {"text": text, "mode": "zh", "speaker": speaker}, ensure_ascii=False
    ).encode("utf-8")
    request = urllib.request.Request(
        endpoint, data=body, headers={"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read()
        rate = int(response.headers.get("X-Sample-Rate", SAMPLE_RATE))
        audio_format = response.headers.get("X-Audio-Format", "pcm_s16le")
    if rate != SAMPLE_RATE or audio_format != "pcm_s16le":
        raise ValueError(f"unexpected audio format {rate} Hz {audio_format}")
    if not data or data.startswith(b"RIFF") or len(data) % 2:
        raise ValueError(f"unexpected PCM response ({content_type}, {len(data)} bytes)")
    if any(data[: int(SAMPLE_RATE * 2 * LEAD_SILENCE)]):
        raise ValueError("Expected a clean 120 ms preroll before speech")
    return data


def write_wav(path: Path, pcm: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with wave.open(str(temporary), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(pcm)
    temporary.replace(path)


def validate_wav(path: Path) -> float:
    with wave.open(str(path), "rb") as audio:
        if (
            audio.getnchannels() != 1
            or audio.getsampwidth() != 2
            or audio.getframerate() != SAMPLE_RATE
            or audio.getnframes() <= int(SAMPLE_RATE * LEAD_SILENCE)
        ):
            raise ValueError(f"bad WAV format: {path}")
        leading = audio.readframes(int(SAMPLE_RATE * LEAD_SILENCE))
        if leading and any(leading):
            raise ValueError(
                f"WAV does not start with {int(LEAD_SILENCE * 1000)} ms silence: {path}"
            )
        return audio.getnframes() / SAMPLE_RATE


def merge_manifest(manifest_path: Path, entries: dict) -> dict:
    existing = {}
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            raise ValueError("existing manifest root is not an object")
    duplicate = set(existing).intersection(entries)
    if duplicate:
        raise ValueError(f"qids already exist in manifest: {sorted(duplicate)[:5]}")
    merged = dict(existing)
    merged.update(entries)
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(manifest_path)
    return merged


def write_review_index(path: Path, manifest: dict) -> None:
    header = ["qid", "subject", "file", "spoken_text", "duration", "version", "speaker"]
    lines = ["\t".join(header)]
    for qid in sorted(manifest):
        row = manifest[qid]
        values = [
            qid,
            str(row.get("subject") or ""),
            row["file"],
            str(row.get("spoken_text") or "").replace("\t", " "),
            str(row.get("duration") or ""),
            str(row.get("version") or ""),
            str(row.get("speaker") or ""),
        ]
        lines.append("\t".join(values))
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", type=Path, action="append", default=None)
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE_ROOT)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8095/tts")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--qid", action="append", default=None)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()

    banks = args.bank or DEFAULT_BANKS
    questions = []
    for bank in banks:
        questions.extend(load_questions(bank))
    if args.qid:
        wanted = set(args.qid)
        questions = [question for question in questions if question["qid"] in wanted]
        missing = wanted - {question["qid"] for question in questions}
        if missing:
            raise SystemExit(f"unknown qids: {sorted(missing)}")
    if args.limit:
        questions = questions[: args.limit]
    if not questions:
        raise SystemExit("no questions selected")

    cache_dir = args.cache_root / "xiaoban_question_audio_v1"
    audio_dir = cache_dir / "audio"
    manifest_path = cache_dir / "manifest.json"
    audio_dir.mkdir(parents=True, exist_ok=True)
    if args.fresh and manifest_path.exists():
        manifest_path.unlink()

    plans = OrderedDict()
    for question in questions:
        spoken = synthesis_text(question["spoken_text"])
        version = version_for(spoken)
        speaker = speaker_for(spoken)
        key = cache_key(version, spoken)
        question["_key"] = key
        question["_spoken"] = spoken
        question["_version"] = version
        question["_speaker"] = speaker
        slot = plans.setdefault(
            (version, key),
            {
                "version": version,
                "speaker": speaker,
                "spoken": spoken,
                "qids": [],
            },
        )
        slot["qids"].append(question["qid"])

    failures = []
    durations = {}
    generated = 0
    reused = 0
    started = time.perf_counter()
    for index, ((version, key), plan) in enumerate(plans.items(), 1):
        output = audio_dir / f"{key}.wav"
        if output.is_file():
            try:
                durations[key] = validate_wav(output)
                reused += 1
                continue
            except Exception:
                output.unlink()
        error = None
        for attempt in range(1, 4):
            try:
                pcm = synth(args.endpoint, plan["spoken"], plan["speaker"])
                write_wav(output, pcm)
                durations[key] = validate_wav(output)
                generated += 1
                print(
                    f"[{index}/{len(plans)}] {plan['speaker']} "
                    f"{len(plan['spoken']):3d} chars "
                    f"{durations[key]:5.2f}s {plan['qids'][0]}",
                    flush=True,
                )
                error = None
                break
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                if attempt < 3:
                    time.sleep(1.5 * attempt)
        if error:
            failures.append({"text": plan["spoken"], "qids": plan["qids"], "error": error})
            print(f"FAILED {plan['qids'][0]}: {error}", file=sys.stderr, flush=True)

    if failures:
        failed_path = cache_dir / "failed_generation.json"
        failed_path.write_text(
            json.dumps(failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        raise SystemExit(
            f"{len(failures)} unique prompts failed; manifest was not changed. "
            f"See {failed_path}"
        )

    entries = {}
    for question in questions:
        key = question["_key"]
        plan = plans[(question["_version"], key)]
        entries[question["qid"]] = {
            "qid": question["qid"],
            "subject": question["subject"],
            "type": question["type"],
            "raw_stem": question["stem"],
            "original_spoken_text": question["spoken_text"],
            "spoken_text": plan["spoken"],
            "synthesis_mode": "zh_zero_shot",
            "speaker": plan["speaker"],
            "speed": "default",
            "cache_key": key,
            "file": f"audio/{key}.wav",
            "duration": round(durations[key], 3),
            "lead_silence_ms": int(LEAD_SILENCE * 1000),
            "sample_rate": SAMPLE_RATE,
            "channels": 1,
            "format": "pcm_s16le",
            "reviewed": False,
            "version": question["_version"],
        }

    manifest = merge_manifest(manifest_path, entries)
    write_review_index(cache_dir / "review_index.tsv", manifest)
    counts = {}
    for row in entries.values():
        counts[row["version"]] = counts.get(row["version"], 0) + 1
    summary = {
        "banks": [str(bank) for bank in banks],
        "questions": len(questions),
        "unique_prompts": len(plans),
        "generated": generated,
        "reused": reused,
        "merged_entries": len(manifest),
        "by_version": counts,
        "manifest": str(manifest_path),
        "audio_dir": str(audio_dir),
        "review_index": str(cache_dir / "review_index.tsv"),
        "elapsed_seconds": round(time.perf_counter() - started, 1),
        "total_audio_seconds": round(sum(durations.values()), 1),
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
