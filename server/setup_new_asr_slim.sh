#!/bin/bash
# 精简版：sherpa-onnx 运行只需 python venv + wheel，不需要编译器/ffmpeg
set -x
export DEBIAN_FRONTEND=noninteractive

echo "=== step1: 最小 apt 依赖 ==="
apt-get install -y -qq --no-install-recommends python3-pip python3-venv

echo "=== step2: venv + 清华 pip 源 ==="
rm -rf /opt/banxue-venv
python3 -m venv /opt/banxue-venv
/opt/banxue-venv/bin/pip install -q --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
/opt/banxue-venv/bin/pip install -q numpy sherpa-onnx pillow -i https://pypi.tuna.tsinghua.edu.cn/simple

echo "=== step3: 下载 Paraformer 中文模型 ==="
mkdir -p /opt/banxue/models
cd /opt/banxue/models
if [ ! -f sherpa-onnx-paraformer-zh-2024-03-09/model.int8.onnx ]; then
  wget -q -O pf.tar.bz2 \
    https://hf-mirror.com/csukuangfj/sherpa-onnx-paraformer-zh-2024-03-09/resolve/main/sherpa-onnx-paraformer-zh-2024-03-09.tar.bz2 \
    || wget -q -O pf.tar.bz2 \
    https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-paraformer-zh-2024-03-09.tar.bz2
  tar jxf pf.tar.bz2
fi
ls -la /opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09/ | head

echo "=== step4: 自测 ==="
/opt/banxue-venv/bin/python - <<'PY'
import wave, time
import numpy as np
import sherpa_onnx
w = wave.open('/tmp/sil.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(b'\x00\x00' * 8000); w.close()
rec = sherpa_onnx.OfflineRecognizer.from_paraformer(
    paraformer='/opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09/model.int8.onnx',
    tokens='/opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09/tokens.txt',
    num_threads=8, sample_rate=16000, feature_dim=80, decoding_method='greedy')
with wave.open('/tmp/sil.wav') as f:
    data = f.readframes(f.getnframes())
samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
t0 = time.time(); s = rec.create_stream(); s.accept_waveform(16000, samples); rec.decode_stream(s)
print('decode %.0f ms text=%r' % ((time.time()-t0)*1000, s.result.text))
print('SHERPA_OK')
PY
echo "=== ALL DONE ==="
