# 读音题判分与提示语音 · 2026-12-12 23:00–00:10（已暂停，未部署）

## 起因（真机记录，`E:/xiaoban-dev/src/xiaozhi-server/tmp/server.log` 23:00–23:06）

| 题 | 识别成 | 原判分 | 原因 |
|---|---|---|---|
| YW6X-L01-R1 眨眼、元宵 | 茶眼远宵 | 错 | 考查字 眨→茶；非考查字 元→远 因声调不同也判错 |
| YW6X-L03-R1 迢迢、擢素手 | 乔条 | 错 | 读完迢迢停约 1 秒就收音；2 字被错拆成「乔」对迢迢、「条」对擢素手 |
| YW6X-L03-R2 机杼、脉脉 | 擢素手 | 没能判断 | 上一题提前结束，孩子接着读上一题后半 |
| YW6X-L05-R2 剔出、奄奄待毙 | 踢出咽烟待毙 | 错 | 非考查字 奄奄→咽烟 声调不同 |
| （23:00 大象天空） | — | 错 | 用户故意答错，判错正确 |

提示语音「…里读 zhǎ」：CosyVoice3 把字母拼音念成「ss」「sil」「猪翁」。

## 用户决定

读音题的提示只念正确答案，例如「正确的读音是元宵」。不再念拼音讲解。

## 已改（只在工作区，运行目录未同步）

- `server/xiaoban_service.py`
  - `reading_answer_say(items)`：「正确的读音是：眨眼，元宵。」。整词逐字带读音标记 `{眨|[zh][ǎ]}`，考查字用题目读音，其余字用 pypinyin（按词语上下文）。
  - `tts_pinyin()` 把 zhǎ / shang5 / jia4 转成 CosyVoice3 的 `[声母][带调韵母]`，词表抄自 `E:/CosyVoice3/CosyVoice3/cosyvoice/tokenizer/tokenizer.py`。`plain_say()` 去掉标记。
  - 读音题答错：六下 `grade6_feedback` 的 wrong、三上「没关系，这个这样记」（共 3 处）、单题「提示后再试」`coaching_hint`，统一改为上面这句。网页的 feedback 和 hint 先过 `plain_say`。
  - `judge_reading_hanzi`：考查字严格比较音节和声调；叠词里有一次对就算读到；非考查字只比较音节、不比较声调，对不上时判 unclear，不判错。
  - `judge_reading`：只读了前几个词（前缀能对上）时返回 unclear，请孩子完整再读，不判错。修掉「2 字按 2 词拆」。
- `server/listen_policy.py`：多词读音题开启半句探测。`chars` 设为词语总字数，不够时多等 `extra=1500` 毫秒（共约 2.5 秒静音）。只传字数，不传答案。
- `firmware/xiaozhi_tutor/server/tutorFlow.py`：
  - `_plain()` 用于字幕和日志。
  - `_synthesize` 遇到标记时，直接用 `conn.tts.wav(text, "xiaoban_v1")`，因为普通路径会按英文字母切段，或误选双语音色。
- 测试：`test_tutor_handoff.py` 新增 2 项（今晚的真实转写、标记格式、全题库每字可标）。`test_coach.py` 1 行改为比较 `plain_say(prompt['say'])`。
- 本机 114 项回归全部通过（banxue 虚拟环境）。

## 没完成：标记规则要改，**不能按现状部署**

用 8095 把 280 条（全部读音题，去重）合成，再用 SenseVoice 转写，每字按多音字容忍比较：整词全标记 239/280 通过。失败的有（`evidence/bad.txt`、`evidence/cmp.txt`）：

1. **单字题**：只有一个标记音节时，被念成英文（蜡→love，库→cool，扮→ban）。
2. **轻声**：不带调的韵母读坏了（衣裳、钥匙、萝卜、瞅了瞅、吱呀）。
3. 个别词：小贩→巧饭，依偎→e v，盘旋→谭旋，瞅一眼→丑阴眼。

另外，不加标记时「奄奄待毙」会读成「炎烟」，加标记后读对（`evidence/yan0.wav`、`yan1.wav`）。

**下一步建议**：先跑完普通文字的对照（中断在 135/280，`tmp/pinyin-tts-probe/sweep/plain/`，脚本 `tmp/sweep_plain.py`、`tmp/sweep_asr.py`、`tmp/sweep_cmp2.py`），再定规则：
- 默认不加标记；只给普通文字读错的字，或多音字（pypinyin heteronym 多于一个音）加标记。
- 单字题和轻声不加标记。

定好后重跑 280 条，逐条对比，再回归、同步、重启。声调要人听，转写只能证明音节对。

## 没解决

考查字被识别成另一个字（眨→茶、迢→乔）仍会判错。治本做法：用 SenseVoice 的声学得分比较「期望文字」和「识别结果」，需要先录一批孩子读对、读错的真实音频来定阈值。

## 验证边界

本机测试通过；运行目录未同步（E 盘三处 sha256 仍是改前的 df2823383408 / 7111b1cc0bb3 / fba35d624608）；8092 和语音服务没重启；线上未部署；未刷机；真机未测。

## 回退

工作区：把 `before/` 下的 5 个文件复制回 `server/`、`firmware/xiaozhi_tutor/server/tutorFlow.py`。
`before/test_coach.py` 是从改后文件反推的，只差那一行。运行目录没动，不需要回退。
