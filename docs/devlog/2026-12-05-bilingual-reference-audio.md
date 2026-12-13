# 中英混合参考接入与小伴题库语音缓存重建（2026-12-05）

## 依据

- Notion「05 · 语音生成规范」v2.0-draft（https://app.notion.com/p/42b2eafc9ddc811ab278dfbb3f830a54），本地镜像 docs/语音生成规范-v2.md。
- 用户要求：先把所有预存语音资源打包备份到 E:/xiaoban-dev/backup 后删除，再按新规范重新生成；三条对照试听通过后才重建正式缓存。

## 开工前核对（本地 / 线上分开）

- 权重大小 2,024,682,701 字节，llm.pt SHA-256 = 74d34b01a80c7154670ae75ac372d1b1712c78bceae9f467eb9f1f6f61ec764f，与规范一致（官方 Fun-CosyVoice3-0.5B-2512 RL）。
- 混合参考 docs/devlog/2026-12-05-bilingual-reference/mixed-reference.wav，SHA-256 = e0af36a5671d2dab4a5dd93e3a4529764678a99fafffe51f5b7d3507b04ff57e，与规范一致。
- 用 SenseVoice 复核参考 WAV：mixed-reference 转写为「回答正确，你真棒 hello everyone take a look at the picture」，xiaoban_ref_clean 转写为「回答正确，你真棒」，与参考转写对应。
- 8095 服务原为 v2.0（仅 xiaoban_v1，英语走 instruct2 + speed 0.88），不符合规范；已改造。

## 备份与删除

- 归档：E:/xiaoban-dev/backup/20261205-voice-resources-before-v2/voice-resources-before-v2.tar.gz
- SHA-256：642c716e3f64d644aae4709a9a881de18687a8c8116f1ad5efe86fd1b23d21dd，105,808,279 字节，570 个文件。
- 内容：旧题目缓存 xiaoban_question_audio_v1（532 文件，含 526 WAV + manifest + review）、xiaoban_real_cache_preview（14）、xiaoban_real_cache_preview_v2（11）、旧服务脚本、启动脚本、参考音、改造前工具脚本。
- 校验：归档可完整读取，manifest 在归档内为 789 条；校验通过后删除三处旧语音目录，共删除 557 个文件。
- 回退索引：E:/xiaoban-dev/backup/20261205-voice-resources-before-v2/ROLLBACK.md 与 rollback-index.json。

## 代码与服务改动

1. E:/CosyVoice3/CosyVoice3/xiaoban_tts_v2.py 升级 v2.1
   - 同时注册 xiaoban_v1（纯中文）与 xiaoban_bilingual_v1（混合参考）；启动时校验参考音 SHA-256，不符即拒绝启动。
   - 全部模式走 inference_zero_shot；去掉英文 instruct2 与 speed 0.88；mode=en 仅作兼容别名，落到混合参考。
   - /tts 支持 speaker 字段；/health 返回 speakers、weights、lead_silence_ms，去掉 english_speed。
   - 混合参考复制为 E:/CosyVoice3/CosyVoice3/xiaoban_ref_bilingual_v1.wav（与原文件字节一致，SHA-256 e0af36...）。
2. tools/question_bank.py
   - 缓存版本：纯中文 xiaoban-rl-zh-unified-v1；混读 xiaoban-rl-zh-bilingual-ref-v1。
   - 规则：合成文本含 A-Za-z 即用混合参考与混合版本；纯中文用原普通话参考与中文版本。
   - synthesis_text 增加中文名映射（Chen Jie→陈洁、Mike→迈克、Sarah→萨拉、John→约翰），只在引号外生效；引号内英文保持原拼写。
3. tools/build_question_audio.py
   - 整句一次合成（mode=zh + speaker），不再分段拼接、不再补段间静音；默认覆盖语文/数学/英语三个题库。
   - 每条最多 3 次；任一失败不改 manifest；校验 24 kHz 单声道 pcm_s16le 与开头 120 ms 数字静音。
4. tools/check_audio_transcript.py
   - 自动查漏读（英文 token 缺失）、重复（连续重复与三词短语重复）、串语种（假名/谚文/西里尔）、语种泄漏与异常加长。
5. tools/audit_question_audio.py
   - 增加版本白名单、版本与合成文本一致性、speaker 与版本一致性校验。
6. 新增 tools/build_bilingual_samples.py、tools/check_bilingual_samples.py（三条对照试听生成与 ASR 检查）。
7. tools/build_english_audio.py 标记废弃，直接拒绝运行，避免旧 instruct 路径再产出音频。
8. docs/语音生成规范-v2.md 状态、第 10 节当前状态、变更记录已更新。

## 三条对照试听（试听通过后已获用户确认）

- 目录：docs/devlog/2026-12-05-bilingual-v2-samples/，A=原普通话参考，B=混合参考。
- 01 Good afternoon（题号 EN3S-U2-09-1）：01-zh.wav 5.20 s / 01-bilingual.wav 5.72 s
- 02 watermelon / sandwiches：02-zh.wav 7.36 s / 02-bilingual.wav 7.76 s
- 03 information：03-zh.wav 10.12 s / 03-bilingual.wav 9.20 s
- 全部 24 kHz 单声道 16 bit，开头 120 ms 全零；ASR 6 条 overlap 全 1.0，needs_listen 0，无漏读、无重复、无串语种。
- 试听页 docs/devlog/2026-12-05-bilingual-v2-samples/review.html；说明见 listening-notes.md。
- 用户已在 2026-12-05 01:2x 确认试听通过，授权重建正式缓存。

## 正式缓存重建

- 命令：python -B tools/build_question_audio.py --fresh --report docs/devlog/2026-12-05-bilingual-v2-samples/generation-report.json
- 结果：619 题，364 条唯一文稿，364 个 WAV，manifest 619 条，失败 0，用时 1523.7 s，音频总时长 1890.6 s（按题累计）。
- 版本分布：xiaoban-rl-zh-unified-v1 558 题（xiaoban_v1）；xiaoban-rl-zh-bilingual-ref-v1 61 题（xiaoban_bilingual_v1）。
- 学科分布：语文 407、数学 104、英语 108。
- 产物：E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/（audio/ 364 WAV，manifest.json、review_index.tsv、review.html）。

## 验收

自动审计（python -B tools/audit_question_audio.py）：

- 619 题全部有音频；manifest 文案不符 0；缓存键不匹配 0；版本/说话人不符 0；损坏 0；开头 120 ms 非静音 0；唯一 WAV 364。
- 审计报告：docs/devlog/2026-12-05-bilingual-v2-samples/audit-report.json

转写抽检（SenseVoice，逐题 619 条）：

- 619 条全部检查，mean_overlap 0.989（语文 0.989、数学 0.996、英语 0.984）；needs_listen 0；漏读/重复/串语种/语种泄漏/异常加长均为 0；overlap<0.6 为 0。
- 首轮 flagged 4 条（1 条中文引号词、3 条英文词）按规范第 7 节换样重生成：EN3S-U2-07-1、EN3S-U4-06-1、EN3S-U6-10-1 复检 1.0；YW3S-V2-C045 复检 0.769（不再触发 needs_listen）。
- 报告：docs/devlog/2026-12-05-bilingual-v2-samples/transcript-report.json 与 regeneration-report.json。

人工试听：

- 三条对照已由用户试听通过（英文元音/重音/口音、切回中文音色）。
- 规范第 8 节要求的补充清单：docs/devlog/2026-12-05-bilingual-v2-samples/spotcheck/（最短句 EN3S-U3-12-1、引号英文短句 EN3S-U1-14-1、两个整句英文 EN3S-U3-13-1、含中文名罗马字母 EN3S-R1-01-2、两个版本首末条）。

## 验证边界

- 本地生成通过：是（缓存、审计）。
- 服务加载通过：是（/health 返回 ready、version 2.1、speakers 两个、sample_rate 24000、format pcm_s16le）。
- 线上 / 真机播报通过：未验证；本次只动本机 8095 与本地缓存。

## 回滚

- 回到重建前：见 E:/xiaoban-dev/backup/20261205-voice-resources-before-v2/ROLLBACK.md。
- 本次发布索引：docs/devlog/2026-12-05-bilingual-v2-samples/release-rollback-index.md 与 release-index-v2.json（含 manifest、服务、参考音 SHA-256）。

## 遗留

- 真机播放验证（COM9）与线上服务若使用本地 TTS 的排查。
- spotcheck 人工试听结论回填。
- 若后续修改参考音、提示词、语速、静音或人名映射，必须提升缓存版本并重新验收。
