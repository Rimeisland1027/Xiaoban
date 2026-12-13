# 数学 / 英语全册缓存语音生成（2026-12-04）

## 目标
按「05 · 语音生成规范 v1.0」为已接入本机的数学 104 题、英语 108 题补齐全册缓存语音。

## 结果
| 项目 | 数值 |
| --- | --- |
| 新增题目 | 212（数学 104 + 英语 108） |
| 新增唯一文稿 | 数学 104 + 英语 100 = 204 |
| 新增 WAV | 204 |
| manifest 条目 | 632 → 844 |
| 音频目录文件 | 377 → 581（151,233,110 B） |
| manifest SHA-256 | `d772cf036a2883fd9cc7c5a6bd4ece8de15efacb9d60025ded17391826b64751` |

- 数学沿用缓存版本 `yuwen-full-cosyvoice-clean-v1`（同配方，可与语文共享 WAV）。
- 英语新增版本 `xiaoban-multilingual-cosyvoice-clean-v2`：按中英文脚本分段，中文段 `zh`、英文段 `en`、单字母 `alphabet`，服务端 `english_speed 0.88`；每段 120 ms 前导静音统一到整条 WAV 开头，段间 80 ms。
- 全部新条目 `lead_silence_ms = 120`。

## 验收
- `python -B tools/audit_question_audio.py` → exit 0；619 题缺失 0、文案不一致 0、缓存键不一致 0、文件损坏 0、前导静音异常 0。
- SenseVoice 抽检 212 题：数学均值 0.987（最低 0.828），英语均值 0.961（最低 0.591），整体 0.974。
  - 唯一低分 `EN3S-R1-01-2` 为 ASR 中英切换误听（把 Mike 听成 mi）；单独按英文解码可正确识别 Mike / Sarah / brown / nose，判为识别器现象而非音频缺陷。
- 缓存命中映射模拟通过：`MATH3S-FULL-01-Q01`、`EN3S-U1-06-1` 的 `tutor_audio` 文案比对与文件存在均命中。

## 命令
```bash
python -B tools/build_question_audio.py --bank knowledge_base/shuxue_rj_g3s_full.json
python -B tools/build_question_audio.py --bank knowledge_base/yingyu_pep_g3s_full.json
python -B tools/audit_question_audio.py
python -B tools/build_audio_review_page.py
```

## 产物
- 音频：`E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/audio/`
- 索引：同目录 `manifest.json`、`review_index.tsv`、`review.html`（三科 844 行）
- 证据：本目录 `math-build.log`、`english-build.log`、`audit.json`、`asr-report.json`、`manifest.after.json`

## 回滚
1. 用 `manifest.before-reconstructed.json` 覆盖 `manifest.json`（由当前 manifest 去掉 212 条新增重建，非逐字节原样）。
2. 删除 `added-wavs.json` 列出的 204 个 WAV。
3. 重新生成 `review_index.tsv`、`review.html`。

## 未完成
- 本机小智语音服务未重启，新 manifest 尚未被进程加载（服务启动时读取）。
- 真机试听、缓存命中实测。
- Notion 当日日志（用户要求换回热点后再写）。
