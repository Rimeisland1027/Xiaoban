# 小伴英语语音生成与调试规则

适用范围为英语全册及旧版第一单元题库。用官方 Fun-CosyVoice3-0.5B-2512 RL 权重和小伴参考音色 `xiaoban_ref_clean.wav`。构建前校验 RL 权重 SHA-256。缓存版本为 `xiaoban-english-cosyvoice3-rl-instruct-v1`。

## 合成

- 整道题一次送入 `inference_instruct2`，中英文一起读。语速用 `1.0`，音频为 24 kHz 单声道 PCM，前导静音 120 毫秒。
- 提示词要求按原文读一遍。中文用自然普通话和小伴原有音色，英文用清楚的标准美式发音。提示词只限定普通话和英语，避免添读、翻译和重复。当前英文提示词不包含活泼度和音调要求。
- `afternoon` 在合成输入里写作 `after-noon`，提示模型连起来读，把重音落在 `noon`。题库题干、网页、判分以及用于听写比对的原文保留正常拼写。清单单独记录实际合成输入。

## 调试与验收

1. 用下方构建命令生成到独立目录。单题复试追加 `--qid 题号`。模型报错或输出无效时最多尝试三次，更换随机种子。
2. 核对每道题的清单、原文、音频格式、前导静音和缓存键。用 SenseVoice 的转写筛查漏读、重复、混入其他语言及英文词错读，英语识别误听再结合人工试听确认。
3. 遇到具体发音问题，用 `--qid` 加 `--seed` 在新目录复试。优先核对听错的词，必要时用仅用于合成的音节提示。提示词或发音规则变更时更新缓存版本。试听确认前保留原批次，避免覆盖上一版音频。
4. 单题练习按题号下发，确认题卡和音频对应、从头播到尾并恢复聆听。着重复测英文单词、词组、完整句子和做过音节提示的词。

```powershell
E:/CosyVoice3/.venv310/Scripts/python.exe -B tools/build_english_audio.py --output docs/devlog/english-audio-staging
E:/CosyVoice3/.venv310/Scripts/python.exe -B tools/publish_english_audio.py docs/devlog/english-audio-staging --backup docs/devlog/english-manifest-before.json
```

发布后，新连接读取新版缓存索引。回滚时还原备份索引，并让设备重新连接。旧版 WAV 保存在缓存目录中。

## 当前状态

本机英语批量合成暂停。英语题库音频改由用户选择其他模型生成。旧版合成参数保留供复盘。
