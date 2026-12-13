# 04 · 交付与证据

[Notion 原页](https://app.notion.com/p/4242eafc9ddc814e8966fa785da38688) · 导出于 2026-11-28（Asia/Tokyo）

Notion 最后编辑时间（UTC） `2026-11-26T14:24:12.771Z`

## 镜像

| 日期 | 文件 | 字节 | SHA-256 | 烧录 |
| --- | --- | --- | --- | --- |
| 11-26 | `xiaoban-cardfix-20261126.bin` | 3,844,048 | 7c1b5dcc…5bd04ed8 | ota\_0 |
| 11-26 | `xiaoban-voice-20261126.bin` | 3,843,472 | D1E4A715…76C37650 | ota\_0 |
| 11-24 | `xiaoban-drawer-fix.bin` | 3,842,016 | — | ota\_0 |

## 补丁

- `patches/xiaozhi-reading-window-20261126.patch`（VAD 断句）
- `patches/xiaozhi-reading-asr.patch`（100ms 门槛、空转写）
- `patches/xiaozhi-reading-language.patch`（中文语种提示）
- `patches/xiaozhi-tts-local-drain.patch`（TTS 本地排空）

## 备份

- `/root/reading-window-20261126/`（VAD 三文件）
- `/root/xiaoban-voice-20261126.ITOsdD2A/`（语音联调快照）
- `E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin`

## 验收记录

- 11-24 实机：COM9 烧录、触屏抽屉、字卡 shown（`docs/devlog/logs/20261124-board.log`）
- 11-26 固件：串口 `stale card ignored`，无 `card shown`（`work/live/test_run.log`）
- 回归：7 项通过；语文自答 115/115；VAD 仿真 5/5

## 实物验收顺序

1. 先记录固件版本、当前串口和测试场景，上电观察模型加载及 idle。分别说“小伴”“小伴小伴”“你好小伴”，逐次记录是否出现 MultiNet hit 和听到问候；另播 30 分钟背景音，记命中数和实际监听时长。
2. 顶部向下滑，按顺序看串口的首个有效帧、触摸坐标、drawer opened；再测字卡显示期间能否打开和关闭抽屉。配网和关机改变设备状态，安排在手势确认之后。
3. 家长选课一次，等设备确认，回答“对”，核对实际题干、字卡、提示和收尾；再开机应保持待机，重新选课后应能再确认。用“开始复习”和普通问候分别验证两个入口。

## 2026-11-28 本机独立开发环境

| 项 | 位置 / 值 |
| --- | --- |
| 本机根目录 | `E:\xiaoban-dev\`（`C:\xiaoban-dev` 为 junction），约 3.5 GiB |
| 服务 | 8092 伴学 / 8088 网关页 / 8090 兼容 / 8095 TTS / 8000 WS / 8003 OTA |
| 启停 | `bash scripts/start-all.sh` / `status-all.sh` / `stop-all.sh` |
| 源码 | `src/xiaozhi-server/` 与云端 245 文件逐文件哈希一致（tar `0934490b…`，16,524,397 B） |
| 配置 | `data/remote-config.yaml`（云端生效配置，含密钥）+ 生成的 `src/xiaozhi-server/data/.config.yaml` |
| 模型 | SenseVoiceSmall / sherpa-sense-voice / paraformer-zh / tts-zh / silero-vad，总约 1.6 GB |
| 工作区补丁 | `XIAOBAN_PUBLIC_BASE_URL`（`docs/devlog/2026-11-28-local-migration/`，原文件 `5664db1e…`） |
| 本机证据 | `E:\xiaoban-dev\logs\evidence\`（健康、225 题、鉴权、字卡、9 项回归、8090/8095、E2E、final-status） |
| 交付记录 | `docs/devlog/2026-11-28-local-environment.md`；日志 `02-devlog/2026-11-28.md` |
| 真机基线 | `docs/devlog/2026-11-28-local-migration/device-serial-reset.log`（刷前 App 1.4.5）；读回 `ota_0-20261128-readback.bin`（sha256 `b3f6d320…`）、otadata/分区表 |
| 开发固件 | `firmware/xiaozhi_tutor/xiaoban-localdev-20261128.bin`（3,845,792 B，sha256 `6116ece6…`），只刷 `0x310000` |

**未取得的证据**：真机 OTA / 语音 / 字卡 / 唤醒 / 休眠 / 家长选课上机；应用槽与 otadata 读回；30 分钟误唤醒统计。原因与下一步见交付记录 §7。

## 查证线索

- `docs/devlog/2026-11-23-handoff.md`（业务基线）、`2026-11-22-handoff.md`（板型与早期故障）、`docs/devlog/logs/serial-verification.md`（原始唤醒实验）。
- CST816S 在触摸事件后的短时间内应答；上电时一次无应答不足以定位接线故障。
