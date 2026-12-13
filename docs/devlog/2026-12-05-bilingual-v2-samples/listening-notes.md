# 中英混合参考 · 三条对照试听（2026-12-05）

## 生成条件

- 权重：官方 Fun-CosyVoice3-0.5B-2512 RL，llm.pt SHA-256 74d34b01a80c7154670ae75ac372d1b1712c78bceae9f467eb9f1f6f61ec764f（生成前已核）。
- 合成：整句一次 mode=zh / inference_zero_shot，语速默认 1.0（不传 speed），24 kHz 单声道 pcm_s16le，开头 120 ms 数字静音。
- 参考：A 用 xiaoban_ref_clean.wav（xiaoban_v1）；B 用 docs/devlog/2026-12-05-bilingual-reference/mixed-reference.wav（注册为 xiaoban_bilingual_v1，SHA-256 e0af36a5671d2dab4a5dd93e3a4529764678a99fafffe51f5b7d3507b04ff57e）。
- 混合参考转写：「回答正确，你真棒。 Hello, everyone. Take a look at the picture.」，与系统前缀和 <|endofprompt|> 成对使用；已用 SenseVoice 复核 WAV 内容与转写对应。

## 三个题号与原文

### 01 · Good afternoon（题号：EN3S-U2-09-1）

> 下午见面时，老师对你说：“Good afternoon!” 你会用英语怎么回？

- A（xiaoban_v1）：audio/01-zh.wav 5.2 秒
- B（xiaoban_bilingual_v1）：audio/01-bilingual.wav 5.72 秒

- ASR A：下午见面时老师对你说 good afternoon 你会用英语怎么回
- ASR B：下午见面时老师对你说 good afternoon 你会用英语怎么回

### 02 · watermelon / sandwiches（题号：题库暂未收录（对照样句））

> 野餐时，同学对你说：“Please put the watermelon next to the sandwiches.” 你会把西瓜放到哪儿？

- A（xiaoban_v1）：audio/02-zh.wav 7.36 秒
- B（xiaoban_bilingual_v1）：audio/02-bilingual.wav 7.76 秒

- ASR A：野餐时同学对你说 please put the watermelon next to the sandwiches 你会把西瓜放到哪儿
- ASR B：野餐时同学对你说 please put the watermelon next to the sandwiches 你会把西瓜放到哪儿

### 03 · information（题号：题库暂未收录（对照样句））

> 参观图书馆前，老师说：“You can find more information about the animals in this book.” 想多了解这些动物，你该去哪里找？

- A（xiaoban_v1）：audio/03-zh.wav 10.12 秒
- B（xiaoban_bilingual_v1）：audio/03-bilingual.wav 9.2 秒

- ASR A：参观图书馆前老师说 you can find more information about the animals in this book 想多了解这些动物你该去哪里找
- ASR B：参观图书馆前老师说 you can find more information about the animals in this book 想多了解这些动物你该去哪里找

## 自动检查（SenseVoice）

- 检查 6 条，全部 overlap=1.0，needs_listen=0；无英文 token 缺失、无重复、无外来语种。
- 详见 asr-report.json。自动转写只查漏读/重复/串语种，不判口音；口音必须人工听。

## 人工试听要点

1. 英文元音是否准（afternoon 的 /uː/、watermelon 的 /ɔ/、information 的 /eɪ/、sandwiches 的 /ɪ/）。
2. 重音与语调是否自然，整句英文是否连贯，不像逐词拼接。
3. 切回中文时音色是否仍是原来的小伴（温和、耐心的伴学语气），有没有变声、拖腔或串音。
4. 中文段语速是否与原来一致，句首有无伪音，句尾是否截断。

## 通过之后

1. 按 xiaoban-rl-zh-bilingual-ref-v1（混合）与 xiaoban-rl-zh-unified-v1（纯中文）重建全部 619 道题的正式缓存。
2. 回退索引见 E:/xiaoban-dev/backup/20261205-voice-resources-before-v2/ROLLBACK.md。

- 试听页：C:/Users/Administrator/Desktop/挑战杯/docs/devlog/2026-12-05-bilingual-v2-samples/review.html
