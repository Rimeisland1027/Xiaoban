# 小伴系统提示音：唤醒回应 / 复习引导 / 结束词（2026-12-05）

## 目标

呼叫小伴、开始复习、聊天结束三个条件触发时，从各自预存提示音池随机播一条，替换原来固定单条（唤醒固定「你说。」、15 秒空闲固定「我先休息啦。」、结束口令静默关闭）。

## 文案与预存音

生成目录：E:/CosyVoice3/CosyVoice3/xiaoban_system_audio_v1/
- manifest.json：categories.wake / categories.review_start / categories.goodbye，每条含 text、file、duration、sha256
- audio/：19 条 24 kHz 单声道 16 bit WAV，开头 120 ms 数字静音
- review.html：19 条试听页
- 缓存版本：xiaoban-system-prompts-v1；说话人 xiaoban_v1；统一 zh 零样本；语速默认 1.0

文案（19 条）：
- 唤醒回应（6）：你说。/ 在呢，小伴在。/ 嗯，我在，你说吧。/ 来啦，我听着呢。/ 小伴在呢，怎么啦？/ 我在呀，你慢慢说。
- 复习引导（6）：好呀，我们开始复习吧。/ 来吧，一起看看今天学的内容。/ 那我们开始啦，一道一道来。/ 好，收收心，我们准备复习。/ 行，我们开始复习，先看第一题。/ 好呀，小伴陪你复习今天的内容。
- 结束词（7，15 秒空闲与结束对话口令共用）：我先休息啦。/ 那我先休息啦，需要我再叫我。/ 好，我先歇一会儿，下次见。/ 不聊啦，我先休息，记得叫我哦。/ 那我先退下啦，小伴随时都在。/ 好，先到这儿，我去休息啦。/ 嗯，我先休息，回头见。

生成工具：tools/build_system_audio.py（可复跑，已存在且格式正确的 WAV 会复用）。

## 后端接线

1. core/providers/tts/cosyvoice3_local.py
   - 加载 xiaoban_system_audio_v1/manifest.json；19 条全部进入 fixed 预存映射（命中直接读 WAV，不走 8095 推理）
   - 新增 next_prompt(kind) 从 wake / review_start / goodbye 池随机取一条，返回 {text, file_path}
   - 移除对已删除旧 preview 目录的依赖
2. core/handle/helloHandle.py
   - 唤醒回复优先取 next_prompt("wake")，命中即播预存音；旧单条缓存与默认提示作为兜底；命中预存池时不再触发后台重新合成
3. core/handle/tutorFlow.py（workspace 与运行副本）
   - 新增 _speak_review_start(conn)：进入复习前随机播一条引导词
   - tutor_wake（开机/直接说“复习”）与普通对话里说“开始复习”两条入口都先播引导词，再播课时确认句
4. core/handle/knowledgeVoice.py
   - 有待确认选课时，先播随机引导词，再播确认句
5. core/handle/sleepHandle.py
   - 新增 goodbye_text(conn)：优先从 next_prompt("goodbye") 随机取结束词，失败回落「我先休息啦。」
   - 15 秒空闲与结束口令都走这一句
6. core/handle/receiveAudioHandle.py
   - 命中结束对话口令后改为 enter_sleep(conn, goodbye=True)，结束口令也会播结束词（原来静默关闭）

同步：workspace firmware/xiaozhi_tutor/server/{tutorFlow,sleepHandle,knowledgeVoice}.py 与
E:/xiaoban-dev/src/xiaozhi-server/core/{handle,providers/tts}/ 对应文件已改；helloHandle.py、receiveAudioHandle.py、cosyvoice3_local.py 只有运行副本。

## 验证

- 生成：19/19 成功，40.4 s；全部 24 kHz 单声道 16 bit、开头 120 ms 全零。
- 转写抽检（SenseVoice）：19 条中 18 条 ordered≥0.9；「我先休息啦。」被转写为「我先休息了」（啦/了 混淆，属 ASR 误听，沿用原句）。
- 离线单测：TTSProvider 读出 wake 6 / review_start 6 / goodbye 7，fixed 19 条；next_prompt 随机分布覆盖全部条目；预存 PCM 命中 0.1 ms 读出 71040 字节（未调用 8095）。
- 唤醒播放链路：audio_to_data(预存 WAV) 成功转 32 个 Opus 包。
- 服务重启：02:57:32-39 组件全部初始化成功，8000/8003 监听，OTA 返回 200。
- 未验证：真机/手机实际播报与三处触发的人工听感。

## 回滚

- 改动前文件备份：handoff/2026-12-05-system-prompts/before/
- 回滚：停 8000 服务，把 before/ 下文件复制回对应路径，重启 8000；预存音目录可保留（不影响旧代码）。
- 注意：start-xiaozhi.sh 会把 pythonw 启动器 PID 写成进程号并误报 "exited"，实际子进程已在监听；以 netstat 8000/8003 为准。

## 产物

- E:/CosyVoice3/CosyVoice3/xiaoban_system_audio_v1/（manifest、audio、review.html）
- handoff/2026-12-05-system-prompts/build-report.json、asr-report.json、before/、README.md（本文件）
