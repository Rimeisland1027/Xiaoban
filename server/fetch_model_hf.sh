#!/bin/bash
set -x
DIR=/opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09
mkdir -p "$DIR"
cd "$DIR"

pkill -f "releases/download/asr-models" 2>/dev/null || true

echo "=== 从 hf-mirror 直接拉两个文件 ==="
curl -L --retry 2 --max-time 1800 -o model.int8.onnx \
  "https://hf-mirror.com/csukuangfj/sherpa-onnx-paraformer-zh-2024-03-09/resolve/main/model.int8.onnx"
curl -L --retry 2 --max-time 300 -o tokens.txt \
  "https://hf-mirror.com/csukuangfj/sherpa-onnx-paraformer-zh-2024-03-09/resolve/main/tokens.txt"
ls -lh "$DIR"

echo "=== 自测 ==="
/opt/banxue-venv/bin/python - <<'PY'
import wave, time
import numpy as np
import sherpa_onnx
d = '/opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09'
w = wave.open('/tmp/sil.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(b'\x00\x00' * 8000); w.close()
t0 = time.time()
rec = sherpa_onnx.OfflineRecognizer.from_paraformer(
    paraformer=d + '/model.int8.onnx', tokens=d + '/tokens.txt',
    num_threads=8, sample_rate=16000, feature_dim=80, decoding_method='greedy')
print('model load %.1f s' % (time.time() - t0))
with wave.open('/tmp/sil.wav') as f:
    data = f.readframes(f.getnframes())
samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
t0 = time.time(); s = rec.create_stream(); s.accept_waveform(16000, samples); rec.decode_stream(s)
print('decode %.0f ms text=%r' % ((time.time()-t0)*1000, s.result.text))
print('SHERPA_OK')
PY
echo "=== ALL DONE ==="
