"""Build English question audio with one CosyVoice3 RL instruct call per utterance."""
import argparse
import hashlib
import json
import os
import random
import re
import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from build_question_audio import DEFAULT_CACHE_ROOT, LEAD_SILENCE, SAMPLE_RATE
from build_question_audio import validate_wav, write_review_index, write_wav
from question_bank import EN_VERSION, cache_key, load_questions, synthesis_text

ROOT = Path(__file__).resolve().parents[1]
WEIGHT_SHA256 = "74d34b01a80c7154670ae75ac372d1b1712c78bceae9f467eb9f1f6f61ec764f"
PROMPT = ("You are a helpful assistant. Read the given text exactly once, word for word. "
          "Read Chinese in natural Mandarin, with the warm Xiaoban voice. "
          "Read the English in clear standard American English. "
          "Use Mandarin and English only. Do not translate, repeat, or add words. ")
AFTERNOON_HINT = "Read after-noon smoothly as one English word, with stress on noon. "


def load_model(root):
    model_dir = root / "pretrained_models/Fun-CosyVoice3-0.5B"
    with (model_dir / "llm.pt").open("rb") as f:
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != WEIGHT_SHA256:
        raise ValueError("CosyVoice3 RL weight SHA-256 mismatch")
    os.chdir(root)
    sys.path[:0] = [str(root), str(root / "third_party/Matcha-TTS")]
    sys.modules["wetext"] = sys.modules["ttsfrd"] = None
    import onnxruntime as ort

    original = ort.InferenceSession

    def session(path, *args, **kwargs):
        if str(path).endswith("speech_tokenizer_v3.onnx"):
            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
            options.enable_cpu_mem_arena = False
            options.intra_op_num_threads = 2
            kwargs.update(sess_options=options, providers=["CPUExecutionProvider"])
        return original(path, *args, **kwargs)

    with patch.object(ort, "InferenceSession", session):
        from cosyvoice.cli.cosyvoice import AutoModel
        return AutoModel(model_dir=str(model_dir), fp16=True, load_trt=False, load_vllm=False)


def main():
    raise SystemExit(
        "build_english_audio.py 已废弃：语音生成规范 v2 统一用 tools/build_question_audio.py"
        "（mode=zh + xiaoban_bilingual_v1 混合参考）。"
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosy-root", type=Path, default=DEFAULT_CACHE_ROOT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qid", action="append")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    out = args.output.resolve() / "xiaoban_question_audio_v1"
    plans = defaultdict(list)
    for name in ("yingyu_pep_g3s_unit1.json", "yingyu_pep_g3s_full.json"):
        for q in load_questions(ROOT / "knowledge_base" / name):
            if not args.qid or q["qid"] in args.qid:
                plans[synthesis_text(q["spoken_text"])].append(q)
    if not plans or (args.qid and set(args.qid) != {q["qid"] for group in plans.values() for q in group}):
        parser.error("Unknown or empty question selection")
    model = load_model(args.cosy_root.resolve())
    import numpy as np
    import torch

    entries = {}
    for i, (text, group) in enumerate(plans.items(), 1):
        spoken = re.sub(r"\bafternoon\b", "after-noon", text, flags=re.I)
        instruction = PROMPT + (AFTERNOON_HINT if spoken != text else "") + "<|endofprompt|>"
        key = cache_key(EN_VERSION, text)
        filename = f"audio/{key}.wav"
        target = out / filename
        for attempt in range(3):
            if target.exists():
                try:
                    duration = validate_wav(target)
                    break
                except (ValueError, EOFError, OSError):
                    pass
            try:
                seed = args.seed + attempt
                random.seed(seed)
                np.random.seed(seed)
                torch.manual_seed(seed)
                frames = model.inference_instruct2(spoken, instruction, "xiaoban_ref_clean.wav",
                                                  stream=False, speed=1.0, text_frontend=False)
                audio = torch.cat([frame["tts_speech"].cpu() for frame in frames], dim=1)
                if not torch.isfinite(audio).all() or audio.abs().max() < 0.005:
                    raise ValueError("Invalid or silent output")
                samples = (audio.clamp(-1, 1) * 32767).numpy().astype("<i2").tobytes()
                write_wav(target, bytes(2 * int(SAMPLE_RATE * LEAD_SILENCE)) + samples)
                duration = validate_wav(target)
                break
            except Exception:
                if attempt == 2:
                    raise
        print(f"[{i}/{len(plans)}] {group[0]['qid']} {duration:.2f}s", flush=True)
        for q in group:
            entries[q["qid"]] = dict(qid=q["qid"], subject=q["subject"], type=q["type"],
                                     raw_stem=q["stem"], original_spoken_text=q["spoken_text"],
                                     spoken_text=text, synthesis_input=spoken, instruction=instruction,
                                     speed=1.0, cache_key=key, file=filename, duration=round(duration, 3),
                                     lead_silence_ms=120, sample_rate=SAMPLE_RATE, channels=1,
                                     format="pcm_s16le", reviewed=False, version=EN_VERSION)
    manifest = out / "manifest.json"
    tmp = manifest.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    tmp.replace(manifest)
    write_review_index(out / "review_index.tsv", entries)
    print(f"{len(entries)} questions, {len(plans)} unique utterances", flush=True)


if __name__ == "__main__":
    main()
