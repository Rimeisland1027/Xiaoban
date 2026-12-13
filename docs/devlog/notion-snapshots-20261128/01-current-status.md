# 01 · 当前状态与交接

[Notion 原页](https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c) · 导出于 2026-11-28（Asia/Tokyo）

Notion 最后编辑时间（UTC） `2026-11-27T14:09:50.241Z`

## 截至 2026-11-28 12:55（本机独立开发环境）

- **本机**：`E:\xiaoban-dev\`（`C:\xiaoban-dev` 为 junction）。服务 8092 / 8088 / 8090 / 8095 / 8000 / 8003；`bash scripts/start-all.sh`、`status-all.sh`、`stop-all.sh`。
- **本机通过**：225 题、9 项回归、调试 401/下发/字卡 16200B、OTA、WebSocket 握手、模拟设备语音判分（语文「衣裳」、英语「Hello」good）、15 秒空闲休眠。证据在 `E:\xiaoban-dev\logs\`，交付记录 `docs/devlog/2026-11-28-local-environment.md`。
- **真机**：已烧 DEV-ONLY 开发固件 `xiaoban-localdev-20261128.bin`（sha256 `6116ece6…`，只写 `ota_0`）；设备连 Windows 热点得 `192.168.137.111`，本机 OTA 成功、字卡上屏、WS/麦克风→ASR 打通。**真机“答对”判分未取得**（房间人声干扰）；刷前读回镜像 sha256 `b3f6d320…` 可回滚。
- **云端**：只读核对，服务 active（8092/8090/8000/8003），关键文件与模型哈希见 `E:\xiaoban-dev\logs\cloud-baseline.md`；未部署。
- **待办**：安静环境下补真机答对判分、唤醒词/30 分钟误唤醒、主动休眠、家长选课上机；联调结束按 §10 清理热点/防火墙。

## 截至 2026-11-26 23:20

- **固件**：COM8 的 `ota_0` = `xiaoban-cardfix-20261126.bin`（3,844,048 B，SHA-256 7c1b5dcc…5bd04ed8）。串口确认：`STATE: idle` 后出现 `stale card ignored`，无 `card shown`。
- **小智服务**：已部署今日版本（ASR 首个回答 100ms 门槛、读词断句 1000ms、最短语音 120ms、空转写交回复习、TTS 本地排空）。备份 `/root/reading-window-20261126/`、`/root/xiaoban-voice-20261126.ITOsdD2A/`。
- **8092**：已部署同音容错判分、选择题 `display_text`、跳题调试入口 `POST /api/set_start`。
- **11 月 27 日人工验证**：用户已人工验证语文第一课，反馈没有大问题。
- **待验证**：选择题纯文字长题干和长选项的换行、三个唤醒词命中率与 30 分钟误唤醒率。
- **11 月 27 日休眠功能**：整句休眠口令和空闲 15 秒固定结束语已部署小智语音服务，WebSocket 测试验证主动断开与超时播报后断开。真机待验收，线上回滚备份在 `/root/2026-11-27-voice-sleep/`。见 [小伴开发日志｜2026-11-27](02-%E5%BC%80%E5%8F%91%E6%97%A5%E5%BF%97/2026-11-27.md)。
- **回滚**：固件原槽备份 `E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin`；服务端按上述备份目录恢复后重启。
- **11 月 27 日复习题调试页**：225 道题可在网页按 `qid` 或题干搜索并一键下发，跳过正式选课确认。浏览器、模拟语音链路、本地回归及固件编译均通过。网站和两项后端已部署，COM8 已刷调试固件。公网网页直达、认读字卡、长选择题播报及回到聆听均经真机串口验证。见 [小伴开发日志｜2026-11-27](02-%E5%BC%80%E5%8F%91%E6%97%A5%E5%BF%97/2026-11-27.md)。

## 接手三步

1. 读「00 · 开工必读」。
2. 读本页，确认固件与服务端的真实版本。
3. 拉「02 · 开发日志」里最新一篇，再动手。

## 维护对象

| 维护对象 | 入口 | 核对什么 |
| --- | --- | --- |
| 家长选课 | `web/xiaoban/index.html`、`server/xiaoban_service.py` | `/api/select` 保存后用 `/api/selection` 核对课时 |
| 确认与出题 | `legacy/tutorFlow-20261126.py`、`server/xiaoban_service.py` | 说“开始复习”进入；确认与判分由题库服务执行 |
| 题库 | `knowledge_base/*.json` | 语文 6 条目/10 课时/125 题；按课时全量复习 |
| 字卡 | `server/pinyin_map.json`、`tutor_feed.cc`、`legacy/xiaoban_display.cc` | 认读题出 1bit 卡；选择题走纯文字 |
| 唤醒 | `firmware/xiaozhi_wake_xiaoban/`、`tools/srmodels_dump.py` | MultiNet “小伴”，保留“你好小智” |
| 触摸 | `cst816_touch.cc`、`legacy/xiaoban_display.cc` | I²C 0x15，SDA GPIO1 / SCL GPIO2 |

## 历史基线

- `docs/devlog/2026-11-23-handoff.md`（业务基线）、`2026-11-22-handoff.md`（板型与唤醒）
- 日志：「小伴开发日志｜截至 2026-11-24」、11-25、11-26 三篇在「02 · 开发日志」下
