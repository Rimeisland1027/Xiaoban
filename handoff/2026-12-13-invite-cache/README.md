# 复习邀请与固定话术预生成语音 · 2026-12-13

## 做了什么

- 课程开场和进度提示先合成成 WAV。播报时按「课名 + 进度」拼成一条音频发送，中间留 120 毫秒，设备只启动一次播放。
- 共 291 条录音、293 个键，详见 `clips.json`、`raw/index.json`：
  - `title:` 126 节课的开场，例如「你好！今天练《秋天的雨》。」较长的课名用口语简称播报，屏幕仍显示完整课名。
  - `new`：「现在开始吗？」
  - `warm:1–5`：「先复习N道旧题，现在开始吗？」
  - `resume:1–135`：「上次练到第N题了，要接着练吗？」
  - `daily:1–5`：「你好！今天有N道题可以复习。现在开始吗？」
  - `fixed:` 26 句固定话术，例如「答对了。」「我没听清，请再说一次。」
- 匹配规则（`firmware/xiaozhi_tutor/server/reviewAudio.py`）：
  - 只认完全相同的固定句，或 `course_plan` 和 `knowledge_identity` 生成的四种邀请模板。
  - 课名或题号不在缓存里、模型自由发挥，或缓存文件校验和不对时，整句改为实时合成，不会半句录音半句合成。
  - 双语音色的句子不走缓存。
- 接入点：
  - `tutorFlow._synthesize`：先查邀请缓存。
  - `cosyvoice3_local.pcm`：先查固定话术。缺少 `reviewAudio` 时，导入失败也会自动退回实时合成。这项是交接时补的。

## 质量检查

- 全部 291 条用 SenseVoice 转写比对，同时检查首尾静音。
  - 先后重录 26 条，列表见 `fixes.jsonl`，重录后的原始音频在 `fix/`。
  - 英语标题改成「第一单元，Hello!」。
  - 「二道题」改成「两道题」。
  - 修了结尾被截断、末尾多出语气音的录音，包括《听听，秋的声音》《秒的认识》、第 55 题、第 103 题。
- 打包：只裁掉首尾静音，两端各保留 65 毫秒，用 sha256 命名，写入 `manifest.json`。复查结果见 `recordings.json`：
  - 首尾余量最少 65 / 35 毫秒。
  - 18 条转写和原文不一致，都是同音字或英语拼写差异，例如负数→复数、即兴发言→急性发炎、Colours→colors、Mike's→max。不是读错。
- 全部 17061 种邀请组合都能命中缓存（126 课 × 新课、热身 1–5、续练 1–135）。拼接耗时中位 0.27 毫秒，p95 为 0.31 毫秒。
- 播放基准（`benchmark.py`，用本机 Opus 编码器模拟进度查询和网络发送，跑 20 次）：
  - 工作区版本：缓存读取 0.33 毫秒，到第一批音频准备发送 57.5 毫秒。
  - 运行目录版本（`--live`，见 `bench-live.log`）：0.31 / 57.4 毫秒，没有调用 TTS。
  - 真机还要再加连接、进度查询和设备播放的时间。

## 状态

- 本机：136 项回归通过，其中 `test_invite_audio.py` 4 项。
- 本机运行目录：已同步并重启小智语音，六个端口正常。
  - 同步到 `E:/xiaoban-dev/src/xiaozhi-server/core/handle/`：`reviewAudio.py`、`tutorFlow.py`、`invite_audio/`（291 个 WAV 和 `manifest.json`）。
  - 同步到 `core/providers/tts/`：`cosyvoice3_local.py`。
  - `knowledgeVoice.py` 没有改动。
- 线上：未部署公网。
- 真机：未刷机，也不需要刷，只改了服务端。设备外放和唤醒到出声的总延迟都还没测。
- 课名用的是口语简称，语气和停顿只抽样听过，没有 291 条逐条人工试听。

## 维护

- 新增课程，或课程标题改了：没有缓存的课自动走实时合成。要补缓存时依次运行：
  1. `generate.py`（写到 `raw/`前，先把 `folder` 指向 `raw`，或者先移出旧文件）
  2. `check.py` 和 `status.py`
  3. `fix.py 序号=文本`
  4. `pack.py`
  5. `audit.py`
  6. 把 `packed/` 复制到 `firmware/xiaozhi_tutor/server/invite_audio/`，再同步运行目录。
- 改了邀请文案：`reviewAudio.keys()` 的正则要一起改，否则不会命中缓存，会全部走实时合成。

## 回退

1. 停止小智语音。
2. 把 `runtime/` 下的 `tutorFlow.py`、`knowledgeVoice.py` 复制回 `core/handle/`，`cosyvoice3_local.py` 复制回 `core/providers/tts/`。
3. 删除 `core/handle/reviewAudio.py` 和 `core/handle/invite_audio/`。
4. 运行 `bash E:/xiaoban-dev/scripts/start-xiaozhi.sh`。

工作区的原件在 `before/`。不涉及数据库和配置。
