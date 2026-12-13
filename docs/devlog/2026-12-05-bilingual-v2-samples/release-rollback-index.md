# 语音缓存 v2 发布与回退索引（2026-12-05）

## 本次发布

- 规范：docs/语音生成规范-v2.md
- 合成：整句 mode=zh / inference_zero_shot，语速默认 1.0，24 kHz 单声道 pcm_s16le，开头 120 ms 数字静音。
- 说话人：纯中文 xiaoban_v1；英语题与中英混读 xiaoban_bilingual_v1（混合参考）。
- 缓存版本：纯中文 xiaoban-rl-zh-unified-v1；混读 xiaoban-rl-zh-bilingual-ref-v1。
- manifest：E:\CosyVoice3\CosyVoice3\xiaoban_question_audio_v1\manifest.json（SHA-256 316f47bb35c49218a3c90d6560a4f68366efc9811ff4088e1ff7088f393b6881）
- WAV 数：364，manifest 条目：619，总时长：2455.6 秒，占用：86.6 MB。
- 服务：E:/CosyVoice3/CosyVoice3/xiaoban_tts_v2.py（SHA-256 422bcf6ea36fc5480bb3f91d4f9e49bcd67aa97a2e20e8aae57d5bb5f43ea0b1）

## 回退到重建前（全量旧缓存）

- 归档：E:\xiaoban-dev\backup\20261205-voice-resources-before-v2\voice-resources-before-v2.tar.gz
- 归档 SHA-256：642c716e3f64d644aae4709a9a881de18687a8c8116f1ad5efe86fd1b23d21dd
- 步骤见：E:\xiaoban-dev\backup\20261205-voice-resources-before-v2\ROLLBACK.md

