# 英语预存语音按 CosyVoice3 RL 权重重新生成（2026-12-04 夜）

## 结论
英语 108 题已用 **CosyVoice3 RL 权重**（`llm.pt` SHA-256 `74d34b01…ec764f`）重做缓存语音，审计通过、抽检无低分。第一版专用 instruct 脚本作废，原因见下。

## 权重
- 新权重文件名 `llm.rl.pt`（2,024,682,701 B），已替换为 `pretrained_models/Fun-CosyVoice3-0.5B/llm.pt`。
- 基础版权重归档：`E:/CosyVoice3/backups/Fun-CosyVoice3-0.5B/llm.pt.20261128`（2,024,669,519 B）。
- 结构核对：293 个参数键、形状与基础版逐项一致；8095 用新权重重启并通过 `/health`。

## 两版方案与取舍
| 方案 | 结果 | 处理 |
| --- | --- | --- |
| `tools/build_english_audio.py`（整句一次 instruct，speed 1.0，长提示词） | 3/108 把提示词念进正文（"do not translate repeat…"）；`EN3S-R1-01-2` 56 字只合出 4.4 s，句子被截断 | 作废，100 个 WAV 已删除（21.9 MB） |
| 服务端分段（`zh`/`en`/`alphabet`，英文 0.88，120 ms 前导，段间 80 ms） | 108 题全量重做，抽检均值 0.975、低分 0、无提示词泄漏 | 采用，版本 `xiaoban-english-cosyvoice3-rl-service-v1` |

## 数字
| 项目 | 数值 |
| --- | --- |
| 英语题目 | 108（100 条唯一文稿） |
| 新增 WAV | 100 |
| 英语音频总时长 | 548.8 s |
| manifest 条目 | 789（语文 532、数学 149、英语 108） |
| 音频目录 | 626 → 526 个 WAV（删掉 100 个作废 instruct 文件） |

## 验收
- 审计 `python -B tools/audit_question_audio.py` → exit 0；619 题缺失 0、文案 0、缓存键 0、损坏 0、前导静音 0。
- SenseVoice 抽检 108 条：均值 0.975、最低 0.667、`needs_listen` 1 条（`EN3S-U5-03-1`，juice 被听成 rose）、提示词泄漏 0。
- 线上 provider 真实代码：789 条目，`EN3S-R1-01-2` 返回 520,106 B / 3 ms（缓存命中，非动态合成）。
- 试听页已重建：`E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/review.html`（789 行，可按学科/版本筛）。

## 产物与回滚
- 证据：本目录 `english-build.log`（作废版）、`english-service-build.log`、`audit.json`、`asr-report.json`、`english-qids.json`、`english-wavs.json`、`manifest.after.json`。
- 回滚：从 manifest 删除 `english-qids.json` 里的 108 条，再删除 `english-wavs.json` 列出的 100 个 WAV；恢复旧权重用 `E:/CosyVoice3/backups/Fun-CosyVoice3-0.5B/llm.pt.20261128`。

## 未完成
- 真机试听（含 juice、字母 A 两条需人工听感确认）。
- 语文/数学缓存仍是基础版权重的音频，与新权重音色不完全一致；若要统一需按同一方案重做。
- `01 · 当前状态与交接` 的 12-04 段尚未补这条（等真机复测后一次写入，避免插错位置）。
