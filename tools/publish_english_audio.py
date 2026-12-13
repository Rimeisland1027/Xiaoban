"""Publish a structurally verified English audio cache without changing other subjects."""
import argparse
import json
import shutil
from pathlib import Path

from build_english_audio import ROOT
from build_question_audio import DEFAULT_CACHE_ROOT, validate_wav, write_review_index
from question_bank import EN_VERSION, cache_key, load_questions, synthesis_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging", type=Path)
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE_ROOT)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    staged = args.staging / "xiaoban_question_audio_v1"
    live = args.cache_root / "xiaoban_question_audio_v1"
    incoming = json.loads((staged / "manifest.json").read_text(encoding="utf8"))
    expected = {q["qid"]: q for name in ("yingyu_pep_g3s_unit1.json", "yingyu_pep_g3s_full.json")
                for q in load_questions(ROOT / "knowledge_base" / name)}
    if set(incoming) != set(expected):
        raise ValueError("Staged manifest must cover both English banks exactly")
    for qid, row in incoming.items():
        text = synthesis_text(expected[qid]["spoken_text"])
        filename = f"audio/{cache_key(EN_VERSION, text)}.wav"
        if (row["version"] != EN_VERSION or row["spoken_text"] != text
                or row["original_spoken_text"] != expected[qid]["spoken_text"]
                or row["file"] != filename):
            raise ValueError(f"Unexpected staged metadata for {qid}")
        validate_wav(staged / filename)
    live_manifest = live / "manifest.json"
    old = live_manifest.read_bytes()
    current = json.loads(old)
    if any(qid in current and current[qid].get("subject") != "英语" for qid in incoming):
        raise ValueError("An English question ID conflicts with another subject")
    with args.backup.open("xb") as backup:
        backup.write(old)
    for filename in {row["file"] for row in incoming.values()}:
        target = live / filename
        temporary = target.with_suffix(".rl.tmp")
        shutil.copyfile(staged / filename, temporary)
        temporary.replace(target)
    if live_manifest.read_bytes() != old:
        raise RuntimeError("Live manifest changed during publication")
    current.update(incoming)
    temporary = live_manifest.with_suffix(".rl.tmp")
    temporary.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temporary.replace(live_manifest)
    write_review_index(live / "review_index.tsv", current)
    print(f"Published {len(incoming)} English questions, {len(current)} total")


if __name__ == "__main__":
    main()
