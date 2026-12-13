# 小伴服务端本机迁移指南

记录日期 **2026-11-28（Asia/Tokyo）**。目标机器是当前 Windows 11 开发机，工作区为 `C:\Users\Administrator\Desktop\挑战杯`。

## 给 DeepSeek 的启动指令

在能访问本机终端和项目目录的 DeepSeek 编程代理中使用下面这段话。

> 按本指南把挑战杯小伴搭成可独立启动的本机开发环境。先读工作区的 AGENTS.md、Notion 本地索引里的开工必读、当前交接和最新日志，然后核验机器、线上版本和实机基线。按阶段实际执行、验证并记录结果。优先恢复现有功能，沿用现有模型与判题规则。遇到需要批准的操作时，说明影响、备份和回滚办法，再按 AGENTS.md 处理。可以继续做不依赖该批准的步骤。最终分别汇报本机、云端和真机结果，并指出还有哪些验收没有证据。

## 1. 开工和完成条件

- 依次阅读[开工必读](notion-snapshots-20261128/00-getting-started.md)、[当前状态与交接](notion-snapshots-20261128/01-current-status.md)、[11 月 27 日开发日志](notion-snapshots-20261128/02-devlog/2026-11-27.md)。出问题时再查[操作手册](notion-snapshots-20261128/03-operations/README.md)。历史首页和交接首段的固件、测试数量可能滞后。用最新日志和实际版本核对。
- 交付本机可重启的开发环境，包含家长页、调试页、8092、语音 WebSocket、OTA 和 8090 兼容服务。浏览器可以选择 225 道题，COM8 能从网页直达指定题，真人语音答题和休眠可验收。保留正式云端作为可立即切回的环境。
- 工作区以外的运行数据、代码快照和日志，建议放入 WSL 的 `~/xiaoban-dev/`。按原样留一份只读基线，再在独立开发目录做修改。Git 不可用时，记录文件哈希和明确的备份路径。
- 先排查已有端口和进程。刷机、改分区或启动槽、覆盖配置、部署线上之前，按仓库规则说明影响并取得确认。WSL 安装若涉及启用系统组件、重启电脑，先报告影响。现网停止、改 DNS、公开本机端口属于另行切换的操作。
- 本地使用单独的调试密钥。实际 API 密钥、设备绑定标识、SSH 私钥、完整生产配置和生产数据库留在受控位置。日志只记录服务地址、版本、哈希和脱敏状态。

## 2. 已核对的基线

| 项目 | 2026-11-28 评估结果 |
| --- | --- |
| Windows | Windows 11，Ryzen 9 7945HX，15.2 GiB 内存，RTX 4060 Laptop 8 GiB 显存，D 盘约 98 GiB 可用 |
| Linux 环境 | 已有 `wsl.exe` 入口，未发现已注册发行版，现有入口可能还需启用组件或更新。线上 Python 为 3.12.3 |
| 现网 | 小智 `8000` WebSocket、`8003` OTA，`8092` 伴学 API，`8090` 旧版 Paraformer 服务。三个 Python 进程的内存快照合计约 2.8 GiB |
| 现网语音 | Silero、FunASR／SenseVoiceSmall、EdgeTTS、DeepSeek。小智模型目录约 904 MiB，8090 模型目录约 446 MiB |
| 网络 | 本机最后核对到 `192.168.179.237/24`，最近的 COM8 日志为 `192.168.179.101`。切换前重新取实际地址并确认同网可达 |
| 本地回归 | `python -B -m unittest discover -s server -p test_tutor_handoff.py -v`，现有 9 项通过，包括全部 225 道题的调试下发 |
| 固件 | 11 月 27 日公网验收版本为 `firmware/xiaozhi_tutor/xiaoban-tutor-debug-20261127.bin`，SHA-256 `47e47086139ab79f8524179954e1e5bba2d056ea0cc8f3bf907d98405b8a911d` |

可先给 WSL、依赖、模型和快照预留约 20 GiB，再根据实际占用调整。先用当前 CPU 推理配置联调，记录真实的 ASR、TTS 和开麦耗时。GPU 加速按实测收益安排。

## 3. 阶段 A · 建立可复现的基线

在 Windows 的项目根目录执行只读检查和现有回归。

```powershell
Get-Location
Get-Command wsl, python, ffmpeg
wsl.exe --list --verbose
Get-NetIPAddress -AddressFamily IPv4
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object LocalPort -in 8000,8003,8088,8090,8092
python -B -m unittest discover -s server -p test_tutor_handoff.py -v
Get-FileHash firmware/xiaozhi_tutor/xiaoban-tutor-debug-20261127.bin
```

收集以下输入，先对照哈希、版本和实际路径。

| 输入 | 当前来源 |
| --- | --- |
| 家长页和调试页 | 工作区 `web/xiaoban/{index,debug}.html` |
| 8092 | 工作区 `server/xiaoban_service.py`，线上 `/opt/banxue/xiaoban_service.py` |
| 8090 | `server/bi_service_v3.py` 和线上 `/opt/banxue/models/` 中匹配的模型。区分实际使用的模型与可选模型 |
| 题库 | `knowledge_base/` 的三科 JSON 与 `server/pinyin_map.json`。线上 `/opt/banxue/kb/` 可对照。条目期望为语文 125、英语 55、数学 45 |
| 小智 | 线上当前目录 `/opt/xiaozhi-esp32-server-main/main/xiaozhi-server`。本机 `C:\xz\xiaozhi-server.zip` 是上游归档参考 |
| 小智差异 | 对照线上实际运行源、工作区补丁和 `voice/tutorFlow.py`。关注 11 月 26 日 ASR/VAD/TTS、11 月 27 日休眠、单题调试和长题播报修复 |
| 数据和配置 | 线上数据库为 `/opt/banxue/xiaoban.db`。审查 `data/.config.yaml` 的配置项、依赖版本和模型目录，生成独立的本地配置 |

可用现有 SSH 身份只读核对五项上线文件和版本清单。归档包用于对照，先确认补丁是否已包含在当前代码中，再决定如何应用。线上 Linux 虚拟环境只取版本清单，本机以 Linux Python 3.12 重新安装依赖。依赖清单先检查是否含私有 URL 或访问令牌，再写入迁移记录。

**阶段通过标准**：已有回归全绿，已列出每项输入、版本及来源，能区分上游归档、线上现行和工作区开发版本。

## 4. 阶段 B · 先在本机跑通服务

1. 根据阶段 A 的 WSL 状态选择安装方式，优先 Ubuntu 24.04 和 Python 3.12。安装后确认发行版运行于 WSL2。准备 Python venv、ffmpeg、Opus 运行库和覆盖中文的字体。小智与伴学服务使用各自独立的 venv，依赖以实际基线为准。[Microsoft WSL 安装](https://learn.microsoft.com/windows/wsl/install)
2. 先跑 8092，配置 `XIAOBAN_KB`、`XIAOBAN_ENGLISH_KB`、`XIAOBAN_MATH_KB`、`XIAOBAN_PINYIN`、`XIAOBAN_DB` 和 `XIAOBAN_CARDS`。初次用新建测试数据库和缓存目录。需要旧学情时，再按下方方法导入独立快照。
3. 给 8090 配置项目资源路径、Paraformer 和相应字体，启动后核对它实际用于哪些调用。8092 的旧 PCM 判题分支导入 `bi_service_v3`，小智主复习流程通过 `/api/answer_text` 提交转写。分别按实际用途验证。可选 TTS 模型按现网基线检查。
4. 在同一个 WSL 发行版启动小智。保持 `tutorFlow.py` 中 `http://127.0.0.1:8092/api` 作为内部通信。恢复短答 ASR、读词断句、TTS 排空和当前休眠逻辑。先保留 EdgeTTS 与 DeepSeek，使用维护者配置的本地凭据。
5. 将两套 HTML 通过同源服务提供，建议用 `8088` 展示静态页面，将 `/xiaoban/api/` 代理到本地 `8092/api/`。确保 `Authorization` 和 `X-Xiaoban-Debug-Device` 到达后端，调试页保持相对 API 地址。给 8092 配置独立的 `XIAOBAN_DEBUG_TOKEN`，用实际设备的语音 `client-id` 配置 `XIAOBAN_DEBUG_DEVICE`。模拟联调可先用测试 ID。
6. 修正环境切换入口。建议新增 `XIAOBAN_PUBLIC_BASE_URL`，同时用于正式出题和调试出题生成的绝对字卡 URL。当前两处都写死公网域名。配置小智 OTA 返回开发环境的 WebSocket 地址，并在编译配置为板端指定 OTA 与字卡轮询入口。生产默认配置继续能编译和回退。

### 本机地址契约

| 发起方 | 地址 |
| --- | --- |
| 本机浏览器 | `http://127.0.0.1:8088/xiaoban/` 与 `/xiaoban/debug.html` |
| 小智访问伴学 API | `http://127.0.0.1:8092/api/`，同一 WSL 实例 |
| 真机 OTA | `http://<当前开发机局域网地址>:8003/xiaozhi/ota/` |
| OTA 返回给真机的 WebSocket | `ws://<当前开发机局域网地址>:8000/xiaozhi/v1/` |
| 真机轮询和字卡 | `http://<当前开发机局域网地址>:8088/xiaoban/api/display.json` 和同一入口生成的 `/xiaoban/api/card.bin?k=…` |

以上是开发环境约定。核对 OTA 实际 JSON 和客户端的协议支持后使用。用当前 Windows Wi-Fi 地址或路由器 DHCP 保留地址。优先验证 WSL 镜像网络。若本机版本不支持，则使用 Windows 到 WSL 的端口转发，重启后复核 WSL IP。防火墙只放行测试局域网和所需入口。先用同 Wi-Fi 的另一台设备走一遍，再安排刷机。[Microsoft WSL 网络文档](https://learn.microsoft.com/windows/wsl/networking)

### 可选 · 一致性复制 SQLite

初次联调可跳过。经授权需要迁移原学情时，用现网 Python 的 SQLite Backup API 从只读连接生成一个新文件，再下载已生成的副本。不要直接复制正在写入的数据库主文件。下面是备份创建命令模板，两个参数均须先核对，输出使用已批准的私有目录。[SQLite Online Backup API](https://www.sqlite.org/backup.html)

```bash
python3 - /opt/banxue/xiaoban.db /private/approved-backup/xiaoban.snapshot.db <<'PY'
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

source = Path(sys.argv[1]).resolve(strict=True)
target = Path(sys.argv[2]).resolve()
if target.exists() or source == target:
    raise SystemExit("Choose a new backup path")
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
    with closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("Backup is invalid")
PY
```

先核对传输哈希，再从快照制作可写开发副本。需要清掉旧会话和字卡时，只动开发副本，保留原快照。调试应继续使用独立会话，并验证它不会改变正式进度、掌握度或答题历史。

**阶段通过标准**：本机 8092 健康并返回三科共 225 道题，网页可用；调试接口缺密钥返回 401，正确密钥可下发；小智 WebSocket 能 handshake，OTA 能返回正确地址；用一个模拟设备验证开题、出声和反馈。

在 WSL 开两个终端，用独立配置前台启动，便于看第一轮日志。下面的目录以 `~/xiaoban-dev/` 约定布局为例。实际目录不同则按清单替换。

```bash
# 终端一，载入已准备的本机 XIAOBAN_* 环境后启动伴学服务
cd "$HOME/xiaoban-dev/workspace"
../venvs/banxue/bin/python -B server/xiaoban_service.py

# 终端二，使用开发目录自己的 data/.config.yaml 启动小智
cd "$HOME/xiaoban-dev/xiaozhi-server"
../venvs/xiaozhi/bin/python -B app.py
```

首轮启动稳定后，再提供本机可重复执行的启动、停止和状态检查入口。优先验证 8092 的 `/api/health`、`/api/lessons`，通过反向代理再测调试页和 API。小智以 8000/8003 实际监听和协议响应为准，现网曾出现启动脚本返回后端口尚未就绪。

## 5. 阶段 C · COM8 切换与实机验收

1. 先从另一台同网设备访问 8088、8003 和 8000，并检查 OTA 中的 WebSocket URL。核对 `display.json` 和实际字卡 URL 都指向局域网，下载的 360×360 一位字卡应有 **16,200 字节**。
2. 从工作区板级源码同步到 `C:\xz\xiaoban-voice-20261126` 再编译。板端现状包括写死的 `CONFIG_OTA_VERSION_URL`、`tutor_feed.cc` 的 `DISPLAY_URL` 和原有设备身份。切换地址时保持设备身份及 Wi-Fi 配网数据。不要把临时局域网 IP 设为生产固件默认值。
3. 提交待确认项，说明 COM8 会重启，列出目标镜像 SHA-256 和回滚方案。获准后先读分区表与当前应用槽，核对本机实际 `ota_0` 的偏移和容量，再保存完整读回与哈希。当前交接记录为 `0x310000`、`0x600000`。只有核对通过才按[操作手册](notion-snapshots-20261128/03-operations/incremental-build-app-slot-flash.md)刷应用槽。
4. 在串口确认启动、Wi-Fi、`STATE: idle`。从网页点击「进入此题」，人无需唤醒或说“对”。先测认读字卡 `YW-G3S-U1-L01-P1-M1-Q1`，再在聆听时切换到长选择题 `YW-G3S-U1-L01-P1-M1-Q2`。核对题干与选项上屏、音频播完、重新开麦。语文文字、英语和数学各真人答一题，查实际 ASR 转写和判分反馈。长题的超时限制应只覆盖合成，播报应完整。
5. 再测家长选课、正常“开始复习”和确认、调试后正式进度不变、主动休眠、静默约 15 秒触发休眠、固定结束语和重新唤醒。计时分开记录空闲阈值与合成、播报耗时。

**阶段通过标准**：串口、API 和浏览器记录能对应到具体 `qid`。有真人口答和判分证据。局域网地址、端口与运行方法可复现，电脑重启或地址变更后重新验证。

## 6. 回滚和是否替代云端

- 本机联调失败时，停本机测试服务并恢复本机备份的配置或源码。保留原数据库快照，重新拷一份做下一轮。
- 设备切换失败时，使用本次刷机前从 COM8 读回并校验过的应用槽镜像恢复，经串口确认重新连回云端。现有 11 月 27 日已验收的 `xiaoban-tutor-debug-20261127.bin` 是另一个有哈希的基线。11 月 27 日刷机前的历史读回是更早的镜像，本次以新备份为准。
- 保持云端可用直到本机闭环通过。若以后要替代公网服务，单独评估电脑休眠、断电、离开当前 Wi-Fi、远程访问、域名入口和数据最后同步。落实最终数据写入端，再安排正式切换。
- 完全断网开发是下一阶段。将 EdgeTTS 和普通聊天的 DeepSeek 替换为本地方案后，实测中文发音、英文读词、唤醒到开麦延迟和内存峰值。
- 执行完成后按 `AGENTS.md` 在 Notion「02 · 开发日志」和 `docs/devlog/` 留档。汇报分别标出本机、线上、真机通过项，附日志、镜像 SHA-256 与可实际执行的回滚路径。
