"""用真实 Silero ONNX 回放构造音频，测「句中停顿会不会被当成说完了」。

不接设备、不起服务：直接喂 VADProvider.is_vad，记录 client_voice_stop 在哪个位置置真。

用法（在 E:\\xiaoban-dev\\src\\xiaozhi-server 下跑，或用默认路径）：
    python tools/vad_pause_matrix.py --out tmp/pause-matrix.json

判定口径：
- stopped_during_pause = True  → 句中停顿把这一轮截断了（要修的故障）
- stopped_during_pause = False → 停顿被吞下，继续等；句末停顿才收尾
"""
import argparse
import json
import os
import sys
import wave

import numpy as np
import onnxruntime

SRV = "E:/xiaoban-dev/src/xiaozhi-server"
sys.path.insert(0, SRV)

from core.providers.vad.silero import VADProvider, WINDOW_SAMPLES  # noqa: E402

SR = 16000
MODEL = "E:/xiaoban-dev/models/snakers4_silero-vad/src/silero_vad/data/silero_vad.onnx"


class FakeAsr:
    interface_type = object()  # 非 STREAM → 走批量断句分支


class FakeConn:
    def __init__(self, stage, mode):
        self.client_listen_mode = "auto"
        self.asr = FakeAsr()
        self.client_audio_buffer = bytearray()
        self.client_voice_window = []
        self.last_is_voice = False
        self.client_have_voice = False
        self.client_voice_stop = False
        self.vad_silence_samples = 0
        self.vad_voiced_samples = 0
        self.vad_idle_samples = 0
        self.vad_last_voice_time = 0.0
        self.tutor_stage = stage
        self.tutor_answer_mode = mode
        self._vad_state = np.zeros((2, 1, 128), dtype=np.float32)
        self._vad_context = np.zeros((1, 64), dtype=np.float32)


def make_provider(english_ms, reading_ms, auto_ms):
    p = VADProvider.__new__(VADProvider)
    p.vad_threshold = 0.5
    p.vad_threshold_low = 0.3
    p.frame_window_threshold = 3
    p.silence_threshold_ms = 200
    p.auto_silence_ms = auto_ms
    p.reading_silence_ms = reading_ms
    p.english_silence_ms = english_ms
    p.english_cap_ms = max(english_ms, 6000)
    opts = onnxruntime.SessionOptions()
    opts.inter_op_num_threads = 1
    opts.intra_op_num_threads = 1
    p.session = onnxruntime.InferenceSession(
        MODEL, providers=["CPUExecutionProvider"], sess_options=opts
    )
    return p


def read_speech(path, target_ms=2400):
    """拼出约 target_ms 的连续语音，段落之间只留 120ms，避免被当停顿。"""
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 1, path
        pcm = w.readframes(w.getnframes())
    seg = 120 * 128 * 2
    out = bytearray()
    while len(out) < target_ms * 32:
        out += pcm + b"\x00" * seg
    return bytes(out[: target_ms * 32])


def silence(ms):
    return b"\x00" * (ms * 32)


def run_case(provider, stage, mode, speech, pause_ms, tail_ms=6000):
    """返回 (stopped_during_pause, stop_at_ms, stop_in_tail_ms)"""
    conn = FakeConn(stage, mode)
    audio = speech + silence(pause_ms) + speech + silence(tail_ms)
    step = WINDOW_SAMPLES * 2 * 2  # 1024 样本 = 2048 字节 = 64ms
    speech_ms = len(speech) // 32
    frames = len(audio) // step

    stop_at = None
    for i in range(frames):
        chunk = audio[i * step : (i + 1) * step]
        provider.is_vad(conn, chunk)
        # 本文件测的是「固定阈值」基线：假装探测总判「说完了」，
        # 所以到句末阈值就收尾；语义判断的路径由 test_silence_probe.py 覆盖。
        if getattr(conn, "vad_probe_due", False):
            conn.vad_probe_due = False
            conn.vad_probe_pending = False
            conn.client_voice_stop = True
        if conn.client_voice_stop:
            stop_at = (i + 1) * 64
            break

    if stop_at is None:
        return None, None, None

    gap_start = speech_ms
    gap_end = speech_ms + pause_ms
    during = gap_start <= stop_at <= gap_end
    in_tail = stop_at - gap_end
    return during, stop_at, in_tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", default="E:/xiaoban-dev/data/asr_test16k.wav")
    ap.add_argument("--out", default="tmp/pause-matrix.json")
    ap.add_argument("--english-ms", type=int, default=3500)
    ap.add_argument("--reading-ms", type=int, default=1000)
    ap.add_argument("--auto-ms", type=int, default=650)
    ap.add_argument(
        "--pauses", default="900,1400,1800,2400,3000,3400,3600,4000,4800"
    )
    args = ap.parse_args()

    provider = make_provider(args.english_ms, args.reading_ms, args.auto_ms)
    speech = read_speech(args.wav)
    pauses = [int(x) for x in args.pauses.split(",")]

    # (mode, stage) 组合：英语整句、生字认读、普通对话
    combos = [
        ("english", "review"),
        ("english", "debug"),
        ("reading", "review"),
        ("auto", None),
    ]

    rows = []
    for mode, stage in combos:
        for pause in pauses:
            during, stop_at, in_tail = run_case(provider, stage, mode, speech, pause)
            rows.append(
                {
                    "mode": mode,
                    "stage": stage,
                    "pause_ms": pause,
                    "stopped": during,
                    "stop_at_ms": stop_at,
                    "stop_after_tail_ms": in_tail,
                }
            )
            flag = "STOPPED-IN-PAUSE" if during else "held"
            print(
                f"{mode:8s} stage={str(stage):7s} pause={pause:5d}ms "
                f"stop_at={stop_at} tail={in_tail}  {flag}"
            )

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "threshold_ms": args.english_ms,
                "reading_ms": args.reading_ms,
                "auto_ms": args.auto_ms,
                "rows": rows,
            },
            fh,
            ensure_ascii=False,
            indent=1,
        )
    print(f"\nwrote {args.out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
