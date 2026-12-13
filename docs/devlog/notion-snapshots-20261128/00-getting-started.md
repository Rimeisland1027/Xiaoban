# 00 · 开工必读（每个 agent 先读）

[Notion 原页](https://app.notion.com/p/4242eafc9ddc81a1a6afff866eb80568) · 导出于 2026-11-28（Asia/Tokyo）

Notion 最后编辑时间（UTC） `2026-11-26T14:58:21.631Z`

> 每个 agent 开工前按顺序读：本页 → 「01 · 当前状态与交接」→ 「02 · 开发日志」最新一篇。读完再动代码或线上。

## 一句话

小伴是 ESP32-S3 + 小智 ESP-IDF 5.4.1 + 360×360 ST77916 圆屏的伴学机器人。家长网页选课 → 8092 服务落库 → 设备语音复习（认读、口答、判断、选择题），普通“小伴”唤醒仍可聊天。

## 工程位置

- 板级构建工程：`C:\xz\xiaoban-voice-20261126`（ESP-IDF 5.4.1，板型 `main/boards/xiaoban-lcd/`）
- 可带走源码：工作区 `firmware/xiaozhi_tutor/boards/`、`voice/tutorFlow.py`
- 服务端：`server/xiaoban_service.py`（8092）、`legacy/tutorFlow-20261126.py`（小智端）
- 题库：`knowledge_base/*.json`；家长页：`web/xiaoban/index.html`
- 交接与日志：`docs/devlog/`；调试产物：`work/`

## 线上与烧录

- 服务器：`root@111.170.151.30`（SSH key `~/.ssh/target_ed25519`）；8092 判题、8000/8003 语音
- 重启：`systemctl restart banxue-xiaoban`、`bash /root/restart_xiaozhi.sh`
- 设备：COM8，ESP32-S3 16MB；只刷应用槽 `idf.py -p COM8 app-flash`（ota\_0 0x310000）
- 工作区改完必须同步到构建工程再编译，两步都算改动

## 当前状态（2026-11-26）

- 固件：COM8 的 ota\_0 已是 `xiaoban-cardfix-20261126.bin`，修复复位后卡认读界面。
- 服务端：VAD 断句（读词 1000ms / 最短语音 120ms）、语文全量同音容错、选择题纯文字上屏，均已部署。
- 待验证：完整课时端到端、选择题长题干换行、三个唤醒词命中率与 30 分钟误唤醒率。

## 验证命令

- 服务端回归：`python -B -m unittest discover -s server -p test_tutor_handoff.py -v`（7 项）
- 固件：`idf.py build` + 串口确认无 panic、`STATE: idle`
- 串口读日志：`python work/serial_capture.py`（COM8 115200）

## 操作边界

- 刷机、部署线上、改分区/启动槽、覆盖配置：先说明影响并取得确认再动。
- 本地测试通过 ≠ 线上生效 ≠ 真机通过，三者分开写。
- 汇报：改了哪些文件、行为变化、测试与结果、未验证事项、部署/实机状态、回滚办法。
- 知识库记录：每次工作完成后，必须按本知识库的分区、命名和记录格式，将成果写入对应页面，不得只在聊天中汇报。当天进展写入「02 · 开发日志」当日页；影响当前状态或待验证项时同步更新「01 · 当前状态与交接」；新增或修订操作步骤时更新「03 · 操作手册」；交付物与验收证据归档到「04 · 交付与证据」。本地通过、线上生效、真机通过须分开记录。

## 分区

- 「01 · 当前状态与交接」：最新快照、接手三步、维护对象表
- 「02 · 开发日志」：按日期一页，只记当天
- 「03 · 操作手册」：编译烧录、部署回滚、排障
- 「04 · 交付与证据」：镜像、补丁、备份、验收记录
