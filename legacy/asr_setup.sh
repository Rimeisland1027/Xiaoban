#!/bin/bash
# 在服务器上后台执行：装 cmake/字体、编译 whisper.cpp、下载 base 模型
set -x
export DEBIAN_FRONTEND=noninteractive

echo "=== step1: apt install cmake + CJK font ==="
sudo apt-get update -qq
sudo apt-get install -y -qq cmake fonts-noto-cjk

echo "=== step2: fetch whisper.cpp ==="
cd /home/ecs-user
rm -rf whisper.cpp
if ! git clone --depth 1 https://github.com/ggerganov/whisper.cpp whisper.cpp; then
  echo "github failed, try gitee mirror"
  git clone --depth 1 https://gitee.com/mirrors/whisper.cpp whisper.cpp || exit 1
fi
cd /home/ecs-user/whisper.cpp || exit 1

echo "=== step3: build ==="
cmake -B build -DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF
cmake --build build -j2 --config Release
ls -la build/bin/ 2>/dev/null | head

echo "=== step4: download model ==="
mkdir -p models
if [ ! -s models/ggml-base.bin ]; then
  curl -L --max-time 900 -o models/ggml-base.bin \
    https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-base.bin
fi
ls -lh models/ggml-base.bin

echo "=== step5: smoke test ==="
python3 - <<'PY'
import wave, struct
w = wave.open('/tmp/test_silence.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(b''.join(struct.pack('<h', 0) for _ in range(16000)))
w.close()
print('wav ok')
PY
./build/bin/whisper-cli -m models/ggml-base.bin -l zh -f /tmp/test_silence.wav 2>&1 | tail -3

echo "=== ALL DONE ==="
