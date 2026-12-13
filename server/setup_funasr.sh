#!/bin/bash
set -x
M='iic/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-onnx'
D=/opt/banxue/models/paraformer-zh
mkdir -p "$D"
cd "$D"

echo "=== 1. 从 ModelScope 下载模型（国内快） ==="
for f in model_quant.onnx tokens.json config.yaml am.mvn; do
  if [ ! -s "$f" ]; then
    curl -L -A "Mozilla/5.0" --retry 3 --max-time 900 -o "$f" \
      "https://www.modelscope.cn/models/$M/resolve/master/$f"
  fi
  ls -lh "$f"
done

echo "=== 2. 安装 funasr-onnx ==="
/opt/banxue-venv/bin/pip install -q funasr-onnx onnxruntime \
  -i https://pypi.tuna.tsinghua.edu.cn/simple
/opt/banxue-venv/bin/python -c "import funasr_onnx, onnxruntime; print('funasr_onnx ok, ort', onnxruntime.__version__)"

echo "=== 3. 自测（1 秒正弦，仅验证模型能加载/推理） ==="
/opt/banxue-venv/bin/python - <<'PY'
import time, wave, struct, math
import numpy as np
from funasr_onnx import Paraformer
D = '/opt/banxue/models/paraformer-zh'
t0 = time.time()
model = Paraformer(D, batch_size=1, quantize=True, device_id=-1)
print('load %.1f s' % (time.time() - t0))
# 造 1 秒 300Hz 正弦 wav
w = wave.open('/tmp/beep.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(b''.join(struct.pack('<h', int(3000*math.sin(2*math.pi*300*i/16000))) for i in range(16000)))
w.close()
t0 = time.time()
res = model('/tmp/beep.wav', batch_size=1)
print('decode %.0f ms ->' % ((time.time()-t0)*1000), res)
print('FUNASR_OK')
PY
echo "=== ALL DONE ==="
