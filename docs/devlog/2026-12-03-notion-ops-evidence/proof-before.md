## 11-28 圆屏排版与收音时序

- COM8 的 <code>ota_0</code>，<code>xiaoban-round-ui-localdev-20261128.bin</code>，5,311,680 字节。SHA-256 <code>1bb3fbe06a9e134227f88ee871af940e8af7b5cd2f62e592b381178ecc5bdc0b</code>。
- 刷前 <code>ota_0</code> 完整读回 <code>E:/挑战杯-圆屏排版备份-2026-11-28/ota_0-before.bin</code>，SHA-256 <code>c7ff2eca479822bfc6867301544f246e2c224435ef4650b5cdd98fe80d4ea38d</code>。
- 串口 <code>work/round_ui_typography_serial_20261128.log</code>。三题均在朗读排空后发出首帧答题音频，认读“坝”渲染了 2,437 个灰阶过渡边缘像素。详见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。

## 镜像

| 日期 | 文件 | 字节 | SHA-256 | 烧录 |
| --- | --- | --- | --- | --- |
| 11-26 | <code>xiaoban-cardfix-20261126.bin</code> | 3,844,048 | 7c1b5dcc…5bd04ed8 | ota\_0 |
| 11-26 | <code>xiaoban-voice-20261126.bin</code> | 3,843,472 | D1E4A715…76C37650 | ota\_0 |
| 11-24 | <code>xiaoban-drawer-fix.bin</code> | 3,842,016 | — | ota\_0 |

## 补丁

- <code>patches/xiaozhi-reading-window-20261126.patch</code>（VAD 断句）
- <code>patches/xiaozhi-reading-asr.patch</code>（100ms 门槛、空转写）
- <code>patches/xiaozhi-reading-language.patch</code>（中文语种提示）
- <code>patches/xiaozhi-tts-local-drain.patch</code>（TTS 本地排空）

## 备份

- <code>/root/reading-window-20261126/</code>（VAD 三文件）
- <code>/root/xiaoban-voice-20261126.ITOsdD2A/</code>（语音联调快照）
- <code>E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin</code>

## 验收记录

- 11-24 实机：COM9 烧录、触屏抽屉、字卡 shown（<code>docs/devlog/logs/20261124-board.log</code>）
- 11-26 固件：串口 <code>stale card ignored</code>，无 <code>card shown</code>（<code>work/live/test_run.log</code>）
- 回归：7 项通过；语文自答 115/115；VAD 仿真 5/5

## 实物验收顺序

1. 先记录固件版本、当前串口和测试场景，上电观察模型加载及 idle。分别说“小伴”“小伴小伴”“你好小伴”，逐次记录是否出现 MultiNet hit 和听到问候；另播 30 分钟背景音，记命中数和实际监听时长。
2. 顶部向下滑，按顺序看串口的首个有效帧、触摸坐标、drawer opened；再测字卡显示期间能否打开和关闭抽屉。配网和关机改变设备状态，安排在手势确认之后。
3. 家长选课一次，等设备确认，回答“对”，核对实际题干、字卡、提示和收尾；再开机应保持待机，重新选课后应能再确认。用“开始复习”和普通问候分别验证两个入口。

## 查证线索

- <code>docs/devlog/2026-11-23-handoff.md</code>（业务基线）、<code>2026-11-22-handoff.md</code>（板型与早期故障）、<code>docs/devlog/logs/serial-verification.md</code>（原始唤醒实验）。
- CST816S 在触摸事件后的短时间内应答；上电时一次无应答不足以定位接线故障。

## 11 月 28 日本机与圆屏验收

- 当前 COM8 测试镜像 <code>firmware/xiaozhi_tutor/xiaoban-round-ui-localdev-20261128.bin</code>，5,308,832 字节，SHA-256 <code>07a10a8c04c1430ce5f94ff64b853ce92afd2290c2a095b5600ad580394c5fa8</code>，只刷 <code>ota_0</code>，写后校验通过。
- 刷前当前槽的完整读回 <code>E:/挑战杯-圆屏界面备份-2026-11-28/ota_0-before.bin</code>，SHA-256 <code>c91b95def23186afd8930d95a0c4bd6c03319a626d37fe021eb6bdaa1c37f1d6</code>。源码备份在 <code>docs/devlog/2026-11-28-round-ui/</code>。
- 换行复验见 <code>work/round_ui_serial_wrap_20261128.log</code>，选择题 2 行、长文本 5 行。四页长选项和其他界面模式见 <code>work/round_ui_serial_final_20261128.log</code>。本机迁移证据见 <code>docs/devlog/2026-11-28-local-environment.md</code> 和 <code>E:\xiaoban-dev\logs\evidence\</code>。
- 完整变更见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。
