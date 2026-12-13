# 英语整句口答：句末静音阈值 + 「说没说完」判断 · 2026-12-06

用户在真机测试六下英语整句题时反馈：孩子说句子一慢、句中一卡，就被判成说完了，直接进判分。
同日晚些时候先把阈值从 650ms 放到 2000ms，真机仍抢话；本文件记录第二次改动，这次不是只调数字，
而是**在句末阈值那一刻再判断一次孩子说完了没有**，并提前准备好硬上限。

## 结论先说

| 场景 | 改前（2000ms 固定阈值） | 改后 |
|---|---|---|
| 说完了，回答正常 | 2.0 秒后判分 | 3.5 秒左右判分（半句判断确认后收尾） |
| 句中小停顿 1.4–3.4 秒 | 2.4 秒以上的停顿会被截断 | / 全部吞下 |
| 句中小停顿 3.5 秒以上 | 截断 | 半句判断判为「没说完」→ 最多再等到 6 秒 |
| 答错但确实说完了 | 2.0 秒后判分 | 半句判断仍判「没说完」→ 6 秒硬上限收尾 |

**没有任何路径比改前更早截断**：判断只用来延长等待，不用来提前收尾。

## 改了哪三处

| 文件 | 改动 |
|---|---|
| `core/providers/vad/silero.py` | 英语整句：句末阈值 2000→3500ms；到点先挂探测不结束；`english_cap_duration_ms` 硬上限 6000ms 兜底；起音后探测状态复位 |
| `core/providers/asr/base.py` | 新增 `_probe_turn_end`：把已收到的半句话识别一次，判「说完了」立即收尾，判「没说完」放到硬上限；异常退回原阈值 |
| `core/providers/asr/completeness.py` | **新增**。纯本地判定：词数 + 句末虚词表 + 句末标点。零网络零模型，微秒级 |
| `config.yaml` | `english_silence_duration_ms: 3500`、`english_cap_duration_ms: 6000`、`reading_silence_duration_ms: 1000` |

判分服务 8092 一行没动；认读 1000ms、普通对话 650ms、手动收音均未变。

## 为什么判定放在本机、不用 LLM

本机实测 SenseVoice 对 1–6 秒音频单次识别 0.15–0.37 秒，塞得进 3.5 秒之后的窗口。
但没有用「调一次大模型问它说完了吗」：那要 0.5–2 秒，且每停顿一次就多一次调用。
`completeness.py` 用的是「词数 + 句末虚词」这类可解释规则，判错只影响多等多久，不影响判分结果。

因为判断只延长等待，判定器的两类错误代价并不对称：
- 误判「说完了」→ 行为与改前完全一样（3.5 秒收尾），无新风险；
- 误判「没说完」→ 多等 2.5 秒，到 6 秒硬上限照样收尾。

## 硬上限（应对「答错但说完了」）

孩子答案本身不对时，`completeness` 会一直判「没说完」。硬上限 6000ms 保证这一轮一定收尾：
到点无条件 `client_voice_stop`，照常送判分、照常给反馈或追问。

## 验收记录

### 1. 语义判定单测（9/9）

`tools/test_silence_probe.py` 里的 `unit_cases()`：

| 输入 | 期望 | 结果 |
|---|---|---|
| `I drank.` | 没说完 | PASS（只有 2 个词） |
| `I drank some juice.` | 说完 | PASS |
| `I drank some juice yesterday afternoon.` | 说完 | PASS |
| `I drank some` | 没说完 | PASS（以虚词 some 结尾） |
| `Yesterday I went to the park with` | 没说完 | PASS（以虚词 with 结尾） |
| `Yesterday I went to the park with my parents.` | 说完 | PASS |
| 空串 / 中文作答 / 认读题 | 没说完 | PASS |

### 2. 状态机回放（真实 Silero ONNX，2/2）

`tools/test_silence_probe.py`，用同一段真实语音 + 8 秒尾静音跑帧：

| 用例 | 实测 |
|---|---|
| 探测判「说完了」 | 探测在末字后 3584ms，收尾在 3584ms → 等于句末阈值，不额外拖 |
| 探测判「没说完」 | 探测在 3584ms，收尾在 6080ms → 等于硬上限 6000ms |

### 3. 固定阈值基线对照（`tools/vad_pause_matrix.py`）

| 句中停顿 | 2000ms 旧值 | 3500ms 新值 |
|---|---|---|
| 0.9 / 1.4 / 1.8 s | 吞下 | 吞下 |
| 2.4 / 3.0 / 3.4 s | 截断 | 吞下 |
| 3.6 s 及以上 | 截断 | 截断（边界） |

原始数据 `tmp/pause-matrix-2000.json`、`tmp/pause-matrix-3500.json`（未入库）。

### 4. 回归

伴学服务 `test_tutor_handoff.py`：9/9 OK。

## 状态（三者分开写）

- 本机：已改并重启小智语音服务。启动日志已打印实测生效值：
  `断句阈值: 英语整句 3500ms（硬上限 6000ms） / 认读 1000ms / 普通对话 650ms`；8000/8003 监听，OTA 200。
- 公网：未部署。
- 真机：未复测。今晚唯一还差的证据。

## 还没验证的风险

1. 真机口音、连读、背景噪声下，SenseVoice 对半句话的识别质量未知；判错只影响等待时长，不影响判分。
2. 探测和最终识别会各跑一次 FunASR，同一连接内理论上有并发调用；实测本机未出问题，真机连续复测时需观察。
3. 探测会把半句话落成临时音频文件（沿用现有 `delete_audio_file` 行为），磁盘占用需留意。

## 回退

```bash
cd /c/Users/Administrator/Desktop/挑战杯
cp docs/devlog/2026-12-07-english-silence-3500/before/silero.py \
   /e/xiaoban-dev/src/xiaozhi-server/core/providers/vad/silero.py
cp docs/devlog/2026-12-07-english-silence-3500/before/config.yaml \
   /e/xiaoban-dev/src/xiaozhi-server/config.yaml
rm /e/xiaoban-dev/src/xiaozhi-server/core/providers/asr/completeness.py
# 只停占 8000 的进程，判分服务 8092 不动
bash /e/xiaoban-dev/scripts/start-xiaozhi.sh
```

只想去掉语义判断、保留 3.5 秒：把 `config.yaml` 的 `english_cap_duration_ms` 设为与
`english_silence_duration_ms` 相同（3500），探测判为「没说完」时也就无处可延。

## 复跑

```bash
python tools/test_silence_probe.py        # 判定单测 + 状态机回放
python tools/vad_pause_matrix.py --out tmp/pause-matrix-3500.json   # 固定阈值基线
```
