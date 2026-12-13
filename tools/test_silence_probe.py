"""离线验收：句末探测 + 硬上限的状态机（不接设备、不起服务）。

用真实 Silero ONNX 跑帧，检查三件事：
1. 到 3.5 秒时先挂探测，不结束本轮；
2. 探测判「说完了」→ 立刻结束；
3. 探测判「没说完」→ 放到 6 秒硬上限才结束。
"""
import sys

sys.path.insert(0, "E:/xiaoban-dev/src/xiaozhi-server")
sys.path.insert(0, "C:/Users/Administrator/Desktop/挑战杯/tools")

import numpy as np
import onnxruntime

from core.providers.asr.completeness import answer_looks_complete
from core.providers.vad.silero import VADProvider, WINDOW_SAMPLES

SR = 16000
MODEL = "E:/xiaoban-dev/models/snakers4_silero-vad/src/silero_vad/data/silero_vad.onnx"
SPEECH = "C:/Users/Administrator/Desktop/挑战杯/tmp/speech16k.wav"
ENGLISH_MS = 3500
CAP_MS = 6000


class FakeAsr:
    interface_type = object()


class FakeConn:
    def __init__(self):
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
        self.tutor_stage = "review"
        self.tutor_answer_mode = "english"
        self._vad_state = np.zeros((2, 1, 128), dtype=np.float32)
        self._vad_context = np.zeros((1, 64), dtype=np.float32)
        self.vad_probe_stage = 0
        self.vad_probe_pending = False
        self.vad_probe_extend = False
        self.vad_probe_due = False


def provider():
    import wave

    p = VADProvider.__new__(VADProvider)
    p.vad_threshold = 0.5
    p.vad_threshold_low = 0.3
    p.frame_window_threshold = 3
    p.silence_threshold_ms = 200
    p.auto_silence_ms = 650
    p.reading_silence_ms = 1000
    p.english_silence_ms = ENGLISH_MS
    p.english_cap_ms = CAP_MS
    opts = onnxruntime.SessionOptions()
    opts.inter_op_num_threads = 1
    opts.intra_op_num_threads = 1
    p.session = onnxruntime.InferenceSession(
        MODEL, providers=["CPUExecutionProvider"], sess_options=opts
    )
    return p


def speech_bytes():
    import wave

    w = wave.open(SPEECH, "rb")
    return w.readframes(w.getnframes())


def drive(p, conn, audio, on_frame=None):
    step = WINDOW_SAMPLES * 2 * 2
    for i in range(len(audio) // step):
        p.is_vad(conn, audio[i * step : (i + 1) * step])
        if on_frame:
            on_frame(conn, (i + 1) * 64)
        if conn.client_voice_stop:
            return (i + 1) * 64
    return None


def case(name, decide, expect_offset, expect_probe):
    p = provider()
    conn = FakeConn()
    audio = speech_bytes() + b"\x00" * (32 * 8000)
    probes = []
    last_voice = [0]

    def on_frame(c, t):
        if c.client_have_voice and c.vad_silence_samples == 0:
            last_voice[0] = t
        # 模拟 base.py：看到 due 就清标记、跑判定、回写状态
        if getattr(c, "vad_probe_due", False):
            c.vad_probe_due = False
            probes.append(t)
            if decide:
                c.vad_probe_pending = False
                if decide == "complete":
                    c.client_voice_stop = True
                else:
                    c.vad_probe_extend = True

    stop = drive(p, conn, audio, on_frame)
    probe_off = probes[0] - last_voice[0] if probes else None
    stop_off = stop - last_voice[0] if stop else None
    ok = (
        len(probes) == 1
        and probe_off is not None
        and abs(probe_off - expect_probe) <= 150
        and stop_off is not None
        and abs(stop_off - expect_offset) <= 200
    )
    print(
        f"{'PASS' if ok else 'FAIL'} {name}: 探测在末字后 {probe_off}ms，"
        f"收尾在末字后 {stop_off}ms（期望 探测≈{expect_probe} 收尾≈{expect_offset}）"
    )
    return ok


def unit_cases():
    cases = [
        ("I drank.", "english", False),
        ("I drank some juice.", "english", True),
        ("I drank some juice yesterday afternoon.", "english", True),
        ("I drank some", "english", False),
        ("Yesterday I went to the park with", "english", False),
        ("Yesterday I went to the park with my parents.", "english", True),
        ("", "english", False),
        ("我喝了果汁", "english", False),
        ("选 A", "reading", False),
    ]
    ok = True
    for text, mode, want in cases:
        got, why = answer_looks_complete(text, mode)
        good = got == want
        ok &= good
        print(f"{'PASS' if good else 'FAIL'} 判定 {text!r} -> {got} ({why}) 期望 {want}")
    return ok


if __name__ == "__main__":
    results = [unit_cases()]
    results.append(case("探测判说完了，约 3.5 秒收尾", "complete", 3550, 3550))
    results.append(case("探测判没说完，放到 6 秒硬上限", "incomplete", 6050, 3550))
    print("\nALL PASS" if all(results) else "\nHAS FAILURES")
    sys.exit(0 if all(results) else 1)
