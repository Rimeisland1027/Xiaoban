# 小伴语音联调 · 2026-11-26

本次处理生字认读的同音转写、短答和长句拾音、播报结束后的重新聆听。

## 代码与参数

- [判题服务](../../server/xiaoban_service.py) 按拼音和声调核对认读答案，支持词语里的同音转写。多音字缺少上下文或 ASR 返回空文本时，保留当前题和答题机会。
- [ASR 补丁](../../patches/xiaozhi-reading-asr.patch) 在自动聆听开始后接收首个回答，批量识别的音频门槛是 100 毫秒。Silero 按实际 PCM 的连续静音断句，普通对话与长答默认 650 毫秒，生字读音题默认 360 毫秒。配置项分别为 auto_silence_duration_ms 和 reading_silence_duration_ms。
- [逐轮语言补丁](../../patches/xiaozhi-reading-language.patch) 在 ASR 补丁之后应用。FunASR 对语文认读和单字选择题使用中文，其他对话保留原语言设置。单字选择按同音同调匹配唯一选项，未知转写会请孩子带上下文再说。
- [TTS 补丁](../../patches/xiaozhi-tts-local-drain.patch) 在音频发送结束后直接通知支持本地播放收尾的设备。设备等待解码队列和扬声器缓冲播完，再恢复自动聆听。旧设备和播完即断开的会话仍使用原服务端时序。
- 固件的 application.cc 位于 [boards](../../firmware/xiaozhi_tutor/boards)，application.h 和 WebSocket 源文件位于 [main](../../firmware/xiaozhi_tutor/main)，构建时分别同步至小智工程内的 main/application.cc、main/application.h 和 main/protocols/websocket_protocol.cc。此次使用 ESP-IDF 5.4.1 在 C:\xz\xiaoban-voice-20261126 独立构建。

## 镜像与回退

- [本轮应用镜像](../../firmware/xiaozhi_tutor/xiaoban-voice-20261126.bin) 大小 3,843,472 字节。SHA-256 为 D1E4A715B43D882E03D2157456FEDC35E77219116D4AD40C12B8C4F256C37650，ELF 哈希前缀为 7b361bc15。
- COM8 的实际分区表与构建一致，启动槽为 ota_0，偏移 0x310000，容量 6 MiB。已只写此应用槽，esptool 校验通过，串口确认新镜像启动、MultiNet 就绪和设备进入待机。
- 原应用槽完整读回位于 E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin。SHA-256 为 748FE7A44467E588E6177416862AEFA1AEF19DD3EDC0D3FD266A763E0E61E391。回退时先核对设备分区与启动槽，再把原镜像恢复到同一应用槽。
- 如果另一台语音服务器已应用旧 ASR 补丁，用 [旧补丁](../../patches/xiaozhi-reading-asr-legacy.patch) 在暂存副本上核对反向应用，再检查新版 ASR 与 TTS 补丁。旧英语版的两个条件只含 reading 和 english，撤回时须使用匹配这两个条件的旧补丁版本。保留服务器已有的独立修改。

## 验收记录

本地 6 项服务回归与 255 条数学判分样例通过。模拟 PCM 覆盖唤醒后的首帧、100 毫秒短答、句中 448 毫秒停顿和空转写。服务器上线和真人口语测试结果记录在本节下方。

### 上线检查

已更新线上小智语音服务和 8092 判题服务。线上原有选课确认流程沿用现有配置。已比对 7 个上线文件与暂存版本，检查 8000、8003、8092 的 HTTP 响应，并确认语音服务启动日志中没有 Python 导入错误。

服务器原文件保存在 /root/xiaoban-voice-20261126.ITOsdD2A/snapshot。需要回退时，按原路径恢复备份文件，再重启 banxue-xiaoban.service，并用 /root/restart_xiaozhi.sh 重启小智语音进程。

### 复习入口补充修复

真机已将“开始复习吧”正确转写。线上旧版按完整口令匹配，带“吧”的说法进入通用对话，大模型随后调用了“下一题”工具，屏幕停在 % tutor_next_question。语音流程现在允许完整开始口令末尾的“吧”，继续使用原来的复习确认流程。否定句和包含其他内容的句子仍按普通会话处理。

首次唤醒曾遇到 WebSocket 连接超时，第二次已连通。上线后一次问候的串口记录显示，播放排空到首个麦克风帧就绪间隔约 115 毫秒。这个时间来自设备日志。

复习入口修复后，真机已完成选课确认并显示首题。线上日志记录“坝”先转成英文 B，后转成“大”，“摔”先转成英文 S，后转成“衰”。此次据此增加语文单字的中文识别提示，并用同音同调匹配单字选择题。九个语言模式测试和真实 HTTP 判题回归已通过。

复习口令修复前的 tutorFlow.py 备份位于 /root/xiaoban-voice-20261126.ITOsdD2A/review-entry.9FGLtT1R/tutorFlow.py.before。中文语言提示和单字选择判分修复前的三个文件备份位于 /root/xiaoban-voice-20261126.ITOsdD2A/reading.Ou01Xl5x/snapshot。后两次上线均比对了线上文件并检查了 8000、8003、8092 的 HTTP 响应。

### 复位后卡在认读界面（同日修复）

- **现象**：伴学模式下生字认读断网重连，按 reset 之后，拔数据线、按 BOOT/reset、下滑关机都回不去，屏幕一直停在认读字卡。
- **根因**：服务端 `display.json` 仍是 `rev=192, card=1`（中断的认读题没被清掉）；旧 `TutorFeed` 开机 `s_rev=-1`，4 秒后无条件重放这张卡，字卡挂在 `lv_layer_top` 上盖住待机界面，而且只有服务端改 `rev` 才会消失，与聊天状态完全无关。
- **修复（固件）**：字卡改为跟随会话状态。`TutorFeed` 只在 connecting/listening/speaking 时上屏；回到待机 15 秒后收回；开机时残留字卡只记录 `rev`、不上屏。字卡另支持长按手动退回待机。源码为 [tutor_feed.cc](../../firmware/xiaozhi_tutor/boards/tutor_feed.cc)、[legacy/xiaoban_display.cc](../../firmware/xiaozhi_tutor/boards/xiaoban_display.cc) 和 [.h](../../firmware/xiaozhi_tutor/boards/xiaoban_display.h)，构建工程 `C:\xz\xiaoban-voice-20261126`。
- **镜像**：[xiaoban-cardfix-20261126.bin](../../firmware/xiaozhi_tutor/xiaoban-cardfix-20261126.bin)，3,844,048 字节，SHA-256 `7c1b5dcc77ad2abb02c14006927232e058d8cf3c38d7b26a14f6f0935bd04ed8`。只写 `ota_0`（0x310000），esptool 报 `Hash of data verified`，`FLASH_EXIT=0`。
- **串口验证**：重启后依次出现 `STATE: idle`、`W: TutorFeed: stale card rev=192 ignored: device idle`，全程没有 `card shown`，设备停在待机界面。
- **待办**：真机复测一次完整认读（唤醒→开始复习→字卡出现→答完进下一题），确认字卡仍随题目出现；服务端建议在会话断开或超时时 `set_display(False)`，从源头清掉残留字卡。

### 读词题"不留收音时间"（同日修复）

- **现象**：`坪坝、凤尾竹、洁白` 这道读词题，字卡出来后孩子刚读第一个词，大约 3 秒就换来一句"我没听清"，每轮如此。
- **证据**：21:22 的线上日志里，每轮 ASR 只识别到 "爸。"、"凤。"、"结。"、"平板。"、"平大奉尾。"，只有一次连续读完的 "评坝凤尾竹结白" 判对。说话人开始后只要停顿 360 毫秒，VAD 就把这一轮截断，词与词之间的自然停顿全被当成说完。
- **根因**：`reading_silence_duration_ms` 默认 360 毫秒，比三年级孩子读三个词时的词间停顿还短；同时起音后只看静音长度，没有"至少要说出多少语音"的下限，几十毫秒的噪声或喇叭回声也能结束一轮并触发空识别。
- **修复**：认读模式断句静音 360→1000 毫秒；新增起音后至少 **120 毫秒**真实语音才允许结束（低于这个值按噪声丢弃；单字和"对"这类短答只有 200-300 毫秒，阈值必须低于一个音节，第一版取 320 毫秒时短答被当噪声丢弃、麦克风一直开着，实测空转 20-30 秒）；起音后静默 2.5 秒仍不足就重新等；一直没人说话 10 秒才兜底收尾。改动在 `core/providers/vad/silero.py`、`core/connection.py`（每轮重置新增计数）和 `data/.config.yaml`（`auto_silence_duration_ms: 650`、`reading_silence_duration_ms: 1000`）。
- **题面**：多词读词题改为先由老师读出词语再跟读，例如 `坪坝、凤尾竹、洁白。请跟着我读一遍。`，重试提示为 `跟我读：坪坝、凤尾竹、洁白。`。多音字对比题（同一个字两种读音，如 `真假/假期`、`圈出/羊圈`）保持原提示，不先读，避免直接给答案。改动在 [xiaoban_service.py](../../server/xiaoban_service.py) 的 `speech_stem` 与 `reading_retry_prompt`。
- **部署**：线上 `/opt/xiaozhi-esp32-server-main/main/xiaozhi-server/` 与 `/opt/banxue/xiaoban_service.py` 已更新，原文件备份在 `/root/reading-window-20261126/`，小智服务用 `/root/restart_xiaozhi.sh` 重启、8092 用 `systemctl restart banxue-xiaoban`。补丁见 [xiaozhi-reading-window-20261126.patch](../../patches/xiaozhi-reading-window-20261126.patch)。
- **验证**：VAD 断句仿真 5 项全过（三个词各 0.4 秒、词间停 0.6 秒时整轮直到最后 1 秒静音才结束；读词模式尾静音 0.7 秒不结束；普通对话 0.7 秒结束；0.2 秒噪声不结束；无人说话 10 秒兜底）。线上题面输出已核对：读词题先读词语，多音字题与单字题保持原提示。真机仍需用同一道题复测一轮。

### 语文判分改为全量同音容错（同日）

- **现象**：`"静"字左边是什么，右边是什么` 这道题，孩子读"左边是青，右边是争"，ASR 转写为"左边是氢，右边是蒸"、"左边念轻，右边念轻"，无论怎么说都判不过。
- **根因**：① 判分的关键词提取只保留长度 ≥2 的词，`answer="青、争"`、`accept=["青","争"]` 全被丢掉，**即使字面完全正确也返回 weak**；② ASR 把字名写成同音字（青→氢/轻、争→蒸）。
- **修复**：新增 `_syllables()` 与 `_spoken_match()`（无声调音节序列的包含匹配）。填空/口答的关键词与单字、选择题选项、通用 `accept` 兜底全部改走同音比对，命中比例 ≥0.6 判对、≥0.25 判"有点接近"。口径按维护者要求：**凡具备与答案同音的关键字、词，一律按正确录入**。
- **验证**：语文题库 115 道非认读题用自己的答案作答，修复前 107 good / 8 fuzzy，修复后 115/115 good；新增单测 `test_homophone_answers_count_as_correct`，全量 7 个用例通过。
- **顺带修掉两处线上/仓库漂移**：`display.json` 的 `auto` 恢复为 0（复习由语音口令启动，与已烧录固件一致）；数学确认口播改为"今天学的是数学，秒的认识。对吗？"（数学按课时组织，不再叠加"第几课时"）。

### 选择题上屏（同日）

- **需求**：复习遇到选择题时，屏幕同时显示 A/B/C/D 和四个选项内容；**选项不朗读**，且**不用图片**，整个选择题走纯文字界面。
- **实现**：8092 的 `question_payload()` 对选择题返回 `display_text`（题干 + `A/B/C/D 选项` 四行）且不再生成字卡；`speech_stem()` 对语文选择题只念题干加"请看屏幕，选一个。"。小智端 `_speak(conn, text, display_text)` 只朗读 `text`，把 `display_text` 作为 tts `sentence_start` 的文字下发，设备聊天区即显示整块题目（`lcd_display.cc` 的 chat_message 标签本身就是 90% 宽自动换行，无需改固件）。
- **配套**：选择题可直接报字母（"选D""答案是D""D"）判对，报错字母判 weak，不再落进拼音兜底误判"有点接近"。
- **验证**：选择题载荷 `card_url` 为空、`display_text` 含题干与四行选项、`say` 不含选项；认读题字卡不受影响；全量 7 个用例通过。线上 8092 与小智服务均已重启。
