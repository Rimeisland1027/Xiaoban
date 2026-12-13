# 小伴本机独立开发环境（2026-11-28）

> 目标：按 `docs/devlog/deepseek-local-migration-guide.md`，在不依赖云端的情况下，把家长页 / 调试页 / 8092 / 8090 / 8095 / 语音 WebSocket / OTA 在本机跑起来；沿用现有题库、模型与判题规则；云端保持可立即切回。
> 执行：lead + 3 个子代理（cloud-baseline / local-8092 / local-8090），2026-11-28 12:08–12:55（Asia/Tokyo）。

## 0. 一句话结论

**本机开发环境已可独立启动：8092、8088、8090、8095、8000/8003 全部就绪，225 道题、9 项回归、家长页/调试页、OTA、WebSocket 握手、模拟设备“开题→播报→语音作答→判分→休眠”均在本机闭环验证通过。** 云端仅做只读取证，未部署、未重启。**真机未接入本地环境**：COM8 当前固件 Wi-Fi NVS 被禁用，设备没有可用网络配置，停在扫描状态；未刷机、未做真机语音验收。

## 1. 环境布局（全部在 E 盘一个目录内）

| 路径 | 内容 |
| --- | --- |
| `E:\xiaoban-dev\` | 本机开发根目录，约 3.5 GiB |
| `E:\xiaoban-dev\workspace\` | 开发副本：server / web / knowledge_base / firmware/xiaozhi_tutor/server |
| `E:\xiaoban-dev\src\xiaozhi-server\` | 小智语音服务源码（与云端 245 个文件逐文件 sha256 一致） |
| `E:\xiaoban-dev\src\xiaozhi-server-src-20261128.tar.gz` | 云端源码包，16,524,397 B，sha256 `0934490b…d809d6` |
| `E:\xiaoban-dev\models\` | SenseVoiceSmall(897M)、sherpa-sense-voice(229M，ModelScope 下载)、paraformer-zh(228M)、sherpa-onnx-paraformer-zh(103M，源文件损坏未用)、tts-zh(116M)、silero-vad(6.9M) |
| `E:\xiaoban-dev\venvs\` | `banxue`(8092)、`banxue8090`(8090/8095)、`xiaozhi`(8000/8003) 三个独立 Python 3.12.15 venv |
| `E:\xiaoban-dev\data\` | 运行数据：`xiaoban-dev.db`、卡片、`remote-config.yaml`（云端生效配置，**含生产密钥**）、`llm.json`、`answer*.wav` 测试音 |
| `E:\xiaoban-dev\logs\` | 服务日志与证据（`evidence/`、`cloud-baseline.md`、`local-8092.md`、`local-8090.md`） |
| `E:\xiaoban-dev\scripts\` | 启动/停止/状态/自检/模拟设备脚本 |
| `E:\xiaoban-dev\baseline-ro\` | 工作区只读基线副本（46 文件，含 sha256 清单） |
| `C:\xiaoban-dev` | **junction（目录联接）→ `E:\xiaoban-dev`**，旧脚本/文档里的 C 盘路径继续可用 |

可选清理方式见 `E:\xiaoban-dev\CLEANUP.md`。

## 2. 启动、停止、自检

```bash
cd /e/xiaoban-dev
bash scripts/start-all.sh      # 8092 → 8088 → 8090 → 8095 → 8000/8003
bash scripts/status-all.sh     # 端口 + HTTP 探针
bash scripts/stop-all.sh       # 逆序停止
```

单项：`start-8092.sh` / `start-gateway.sh` / `start-8090.sh` / `start-8095.sh` / `start-xiaozhi.sh`（及对应 stop）。

本机地址契约（当前 Wi-Fi 地址 `10.249.224.7`）：

| 发起方 | 地址 |
| --- | --- |
| 浏览器 | `http://127.0.0.1:8088/xiaoban/`、`http://127.0.0.1:8088/xiaoban/debug.html` |
| 小智 → 伴学 API | `http://127.0.0.1:8092/api/`（`tutorFlow.py` 内固定，未改） |
| 真机 OTA（待网络打通） | `http://10.249.224.7:8003/xiaozhi/ota/` |
| OTA 下发 WebSocket | `ws://10.249.224.7:8000/xiaozhi/v1/` |
| 真机轮询/字卡（待网络打通） | `http://10.249.224.7:8088/xiaoban/api/display.json`、`/xiaoban/api/card.bin?k=…` |

## 3. 本机验证结果（本地通过）

| 项 | 结果 | 证据 |
| --- | --- | --- |
| 8092 健康 | 200 `{"ok":true}`；PID/端口由脚本管理 | `logs/evidence/01-health.txt`、`status-all.sh` |
| 题库 | 16 课；语文 125 + 英语 55 + 数学 45 = **225 题** | `logs/evidence/02-lessons*.json` |
| 调试鉴权 | 无 token → **401**；`Bearer <local-dev-token>` → 200 + 225 题 | `logs/evidence/03a/03b*` |
| 单题下发/领取 | 202 建 run → claim 200；`display.json` 带设备头可见 `debug_id`；字卡 URL 为 `http://10.249.224.7:8088/xiaoban/api/card.bin?k=…` | `logs/evidence/04*` |
| 字卡 | 16,200 字节（360×360 1bit），sha256 `241307e4…e6cc25` | `logs/evidence/04f-card*` |
| 回归测试 | `python -B -m unittest discover -s server -p test_tutor_handoff.py` → **9/9 OK**（2.0 s） | `logs/evidence/05-unittest.txt` |
| 8092 重启 | stop→start 后健康恢复，选课记录跨重启保留 | `logs/evidence/06*` |
| 8088 页面 | 家长页 `200 8460B`、调试页 `200 9310B`，`/xiaoban/api/*` 反代正常，透传 `Authorization` 与 `X-Xiaoban-Debug-Device` | `logs/evidence/status-before-move.txt`、`logs/gateway.log` |
| 8090 兼容服务 | `/health` `{"ok":true,"font":true}`；`/tts?text=你好` 非空 PCM（首块 35 ms）；`/ask` ASR「你好」→ reply「你好，我是小伴。」；`/frame.bin` 16,200 B | `logs/local-8090.md`、`logs/evidence/8090-*` |
| 8095 本地 TTS | 标准 WAV（RIFF，16k/16bit/单声道，44B 头），中文 14,892 B/0.46 s；英文/中英混排新增 SAPI 兜底：`Hello!` 40,024 B、`跟我读一遍：Hello!` 103,350 B | `logs/8095.log` |
| 小智 8000/8003 | 端口监听；OTA POST 返回 `{"websocket":{"url":"ws://10.249.224.7:8000/xiaozhi/v1/"}}`；WS hello 握手成功 | 本文 §3.1 |
| 模拟设备 E2E | 语文认读词「衣裳」→ ASR「衣裳。」→ **good/答对了**；英语「Hello.」→ **good/答对了**；开题播报首帧 283 ms、49 个 Opus 包、RMS 5187（非静音）；空闲 15 秒播「我先休息啦。」后断开 | `logs/evidence/e2e-*.txt` |

### 3.1 小智语音链路（本机）

- 源码与云端一致：`core/handle/tutorFlow.py` sha256 `a38ee22d…78d2895`，`sleepHandle.py` `66f71997…816448`；`data/.config.yaml` 由 `data/remote-config.yaml` 生成本机版（`scripts/make-xiaozhi-config.py`）。
- 模块：VAD=SileroVAD（onnxruntime，本地 onnx 模型）、ASR=SenseVoice（sherpa-onnx，从 ModelScope 下载 239 MB，**非** funasr/torch）、LLM=DeepSeek（沿用云端 `deepseek-v4-flash` 与密钥）、TTS=CustomTTS → 本机 8095。
- 首轮观测：OTA/WS 启动日志正常；`ws://127.0.0.1:8000` hello 往返；模拟设备 8 轮问答中，判分通过 2 题（语文/英语各 1），1 题受 ASR 同音影响（见 §7）。

## 4. 云端核对（只读，未改未部署）

访问通道备注（2026-11-28 12:50 复核）：后台 `ssh root@111.170.151.30` 正常（`banxue-xiaoban` active）；用户本机 TermX 常开 4 个窗口，两台服务器已连，作为校园网抖动时的人工备用通道。`known_hosts` 里另有 `47.94.123.203`，root 公钥被拒（`Permission denied (publickey)`），身份与凭据待确认，未动。

详见 `logs/cloud-baseline.md`。要点：

- 服务：`banxue-xiaoban` active/enabled（8092）、`banxue-bi-v3` active（8090）、xiaozhi-server nohup（8000/8003）、nginx 80/443。
- 哈希：`/opt/banxue/xiaoban_service.py` `5664db1e…`（= 本机改前基线）、`bi_service_v3.py` `e8401be9…`、`core/handle/tutorFlow.py` `a38ee22d…`、`sleepHandle.py` `66f71997…`、`data/.config.yaml` `aace2dc0…`。
- 模型 4 目录 38 文件 1,293,113,438 B，逐文件 sha256 与本地一致；`tts-zh` 3 文件 121,478,002 B 也已补传并核对。
- 源码包 245 个文件与本机解包逐文件一致（5 个含密钥配置按约束清理，1 个 `tmp/server.log` 为本地试跑产物）。

## 5. 真机核对与烧录（COM8，2026-11-28 15:15–15:30）

- 刷前基线：读回分区表确认 `otadata 0xd000`、`ota_0 0x310000/6 MiB`；otadata sector0 `seq=1 state=VALID(2)` → **活动槽 ota_0**；读回 6 MiB 镜像 sha256 `b3f6d320…`，与仓库 `xiaoban-tutor-debug-20261127.bin` 逐字节一致 → 刷前设备在跑 11-27 调试镜像。
- 开发固件：在工作区同步状态上加 3 处 DEV-ONLY 改动（热点 SSID、OTA URL、TutorFeed DISPLAY_URL），`idf.py build` 成功；镜像 `firmware/xiaozhi_tutor/xiaoban-localdev-20261128.bin`，3,845,792 B，sha256 `6116ece6…`。
- 烧录：只写 `0x310000`，esptool 报 `Wrote 3845792 bytes ... Hash of data verified`；未动 bootloader/分区表/model/NVS。
- 上电（`flash-boot-20261128.log`）：连接热点 → `Got IP: 192.168.137.111` → `Ota: Running partition: ota_0` / `Current is the latest version`（打到本机 8003）→ `STATE: idle`；唤醒模型加载完成。
- 真机链路（`device-debug-yishang-20261128.log`）：网页下发题 → `Tutor debug request sent` → WebSocket 建连（client-id=UUID）→ `TutorFeed: card shown`（字卡上屏）→ `STATE: speaking`/`listening` 循环；麦克风→ASR→判分有真实转写（房间人声被识别并回“我没听清”）。
- 未取得：**真机答对判分**。3 轮里设备收到的是房间内人声（如“口小学生那个英语的表达”“就这个样子…”），不是笔记本扬声器播的“衣裳”；需安静环境或人靠近设备说“衣裳”。
- 回滚：`esptool --chip esp32s3 -p COM8 write-flash 0x310000 docs/devlog/2026-11-28-local-migration/ota_0-20261128-readback.bin`（sha256 `b3f6d320…`）。

## 6. 与指南/云端的差异（有意为之，均有原因）

| 项 | 指南/云端 | 本机 | 原因 |
| --- | --- | --- | --- |
| Linux 环境 | WSL Ubuntu 24.04 | 原生 Windows + Python 3.12.15 venv | 本机 `wsl --list --verbose` 无发行版；装 WSL 需启用系统组件并重启，属需批准操作，按“先做不依赖批准的步骤”处理 |
| 依赖源 | PyPI | `https://mirrors.aliyun.com/pypi/simple/` | 校园网无法访问 pypi.org / GitHub；阿里云镜像可用 |
| ASR | FunASR + SenseVoiceSmall（torch） | sherpa-onnx SenseVoice（239 MB onnx） | 规避 torch/funasr 重量依赖；仍是 SenseVoice 模型族，云端 SenseVoiceSmall 已完整搬运备用 |
| TTS | EdgeTTS（微软云） | 本机 sherpa VITS（tts-zh）+ Windows SAPI 英文兜底 | 校园网访问 `speech.platform.bing.com` 超时；沿用项目 8090 已有本地 VITS 模型 |
| 8090 | bi_service_v3 原文件 | `bi_service_v3_local.py`（路径环境变量化） | 避免硬编码 `/opt/banxue`；原文件 sha256 不变 |
| 字卡绝对 URL | 写死 `https://rimeisland.club/xiaoban` | 新增 `XIAOBAN_PUBLIC_BASE_URL`，默认值不变 | 本机字卡需指向 `http://10.249.224.7:8088/xiaoban`；已打补丁（见 §8），默认行为与线上一致 |

## 7. 未验证 / 证据缺口（重要）

> 2026-11-28 15:30 更新：真机已烧开发固件并打通 OTA/字卡/WS/麦克风 ASR（见 §10）。下列 1–2 项已部分完成；剩余缺口见 §10 末。

1. **真机全部未验收**：真机语音、字卡上屏、唤醒词命中、主动休眠、家长选课上机——设备无网络，全部缺证据。
2. **真机联调仅部分完成**：已读回 `ota_0` 并烧 DEV-ONLY 固件，OTA/字卡/WS/麦克风 ASR 打通；真机答对判分、唤醒词、主动休眠仍缺证据（见 §5、§10）。
3. **ASR 同音限制**：本机 SenseVoice 对单字「坝」稳定转成「吧」（轻声），判分 `weak`；「衣裳」「Hello」等词级/英文正常。真人真机是否同样表现未知。
4. **未做 30 分钟误唤醒/唤醒词命中率**：无真机、无麦克风链路。
5. **未替代云端**：本机依赖当前校园 Wi-Fi 地址 `10.249.224.7`（DHCP），地址变化需重跑 `make-xiaozhi-config.py` 并重启小智；未做开机自启与断电恢复。
6. **8092 的 PCM 直传分支**（`/api/answer`、`/api/confirm` 原始 PCM）在无 funasr 时返回空；本机主链路走小智 `/api/answer_text`，不受影响。
7. **云端源码 tar 内含密钥配置**（`data/.config.yaml` 及 4 份备份在 tar 里）：按约束明文只保留 `data/remote-config.yaml` 与运行中的 `src/xiaozhi-server/data/.config.yaml`；tar 作为基线证据未删，清理时请一并删除或重新打包。

## 8. 备份、回滚与清理

- 工作区服务端改动：`server/xiaoban_service.py` 原文件哈希 `5664db1e…`；备份 `docs/devlog/2026-11-28-local-migration/xiaoban_service.py.orig-5664db1e`；补丁 `xiaoban-service-public-base.patch`（26 行）。回滚：用备份覆盖后跑 9 项回归。
- 本机运行数据：`E:\xiaoban-dev\data\xiaoban-dev.db` 为独立测试库，可从零重建；`remote-config.yaml` 含生产密钥，勿外传。
- 服务回滚：`bash scripts/stop-all.sh`；删除 `C:\xiaoban-dev` junction 后再删 `E:\xiaoban-dev` 即完全清理（详见 `E:\xiaoban-dev\CLEANUP.md`）。
- 真机回滚：本次**未刷机**，设备镜像未改动；若后续刷机，先按操作手册读回 `ota_0` 并校验。

## 9. 证据索引

- `E:\xiaoban-dev\logs\cloud-baseline.md`（云端只读取证）
- `E:\xiaoban-dev\logs\local-8092.md`、`local-8090.md`
- `E:\xiaoban-dev\logs\evidence\`（24+ 文件：健康、题库、鉴权、字卡、回归、8090/8095、E2E）
- `E:\xiaoban-dev\logs\evidence\e2e-yishang-20261128.txt`、`e2e-english-20261128.txt`、`e2e-post-migration-20261128.txt`
- `docs/devlog/2026-11-28-local-migration/device-serial-reset.log`（真机串口基线）

## 10. 真机烧录与联调记录（2026-11-28）

- 拓扑：Windows 移动热点 `YIZHENGAWA 0492`（WPA2，密码见受控记录，不在文档明文），热点网关 `192.168.137.1`；设备 IP `192.168.137.111`。
- 本机服务切到热点：xiaozhi `ws://192.168.137.1:8000/...`、OTA `http://192.168.137.1:8003/...`、8092 `XIAOBAN_PUBLIC_BASE_URL=http://192.168.137.1:8088`；新增 3 条入站防火墙规则 `xiaoban-dev-8000/8003/8088`（仅 192.168.137.0/24）。
- 调试设备 ID 改为真机 UUID `e78f2350-77ed-4d48-b079-3fd0e2fb86fa`（此前 `test-device` 导致 display.json 不下发 `debug_id`）。
- 开发固件源码改动（DEV-ONLY，原文件备份 `docs/devlog/2026-11-28-local-migration/firmware-dev/`）：
  1. `main/boards/common/wifi_board.cc`：插入 `ssid_manager.AddSsid("<热点>", "<密码>")`；
  2. `main/boards/xiaoban-lcd/tutor_feed.cc`：`DISPLAY_URL` → `http://192.168.137.1:8088/xiaoban/api/display.json`；
  3. `sdkconfig`：`CONFIG_OTA_VERSION_URL`、`CONFIG_WEBSOCKET_URL` → `192.168.137.1`，`CONFIG_OTA_ALLOW_HTTP=y`。
  工作区 `firmware/xiaozhi_tutor/boards/` 未写入热点/开发地址，生产默认仍是公网。
- 证据：`flash-boot-20261128.log`、`device-debug-yishang-20261128.log`、`device-voice-answer-20261128.log`、`ota_0-20261128-readback.bin(.sha256)`、`partition-table-readback.bin`、`otadata-readback.bin`、`firmware-dev/`、`firmware/xiaozhi_tutor/xiaoban-localdev-20261128.bin(.sha256)`。
- 清理：`powershell -File E:/xiaoban-dev/scripts/hotspot.ps1 stop`；删除 3 条防火墙规则；设备可刷回读回镜像或重烧 11-27 镜像；服务地址改回 LAN/公网。

## 11. 2026-11-28 16:00–16:10 变更通知（音色与 ASR 对齐云端）

- **TTS**：本机曾因校园网不通 Edge 端点而落到本地 sherpa VITS（8095）。现已切回 **EdgeTTS / zh-CN-XiaoxiaoNeural**，与原小伴一致。
- **本地音色下线**：8090（旧兼容）与 8095（本地 WAV TTS）已停止，并从 `start-all.sh`、`watchdog.sh` 移除；需要时仍可手动 `start-8090.sh` / `start-8095.sh`。
- **ASR 对齐云端**：由 sherpa-onnx SenseVoice 换为 **FunASR 1.4.16 + SenseVoiceSmall（torch 2.2.2 CPU）**，与云端同 provider、同模型目录；启动日志 `初始化组件: asr成功 FunASR`，常驻内存约 3.2 GB。
- **为 FunASR 安装的依赖**：numpy 回退 1.26.4、librosa、kaldiio、sentencepiece、jieba、omegaconf、hydra-core、rapidfuzz、einops、six、torch_complex。
- **监听窗**：`scripts/xiaoban-monitor.ps1`，标题「小伴监听」，置顶 2 秒刷新服务/真机/课时/最近一句。
- 设备与网络：真机走手机热点「你是」，设备 `192.168.179.101`，服务端 `192.168.179.237`。
