# 小伴本机开发环境（E:\xiaoban-dev）

本目录是 2026-11-28 为「挑战杯 · 小伴伴学机器人」搭的**本机独立开发环境**，全部运行数据、源码副本、模型、虚拟环境和日志都收在这一个目录里（约 3.5 GiB）。
`C:\xiaoban-dev` 是指向本目录的 junction（目录联接），旧文档里的 C 盘路径因此仍然可用。

## 端口与服务

| 端口 | 服务 | 启动脚本 | 说明 |
| --- | --- | --- | --- |
| 8092 | 伴学 API（选课/出题/判分/字卡/调试） | `scripts/start-8092.sh` | 独立测试库 `data/xiaoban-dev.db` |
| 8088 | 同源网关（家长页/调试页 + `/xiaoban/api` 反代） | `scripts/start-gateway.sh` | `http://127.0.0.1:8088/xiaoban/` |
| 8090 | 旧版兼容服务（Paraformer + 本地 VITS） | `scripts/start-8090.sh` | `/health` `/tts` `/ask` `/frame.bin` |
| 8095 | 本地 WAV TTS（小智 CustomTTS 用） | `scripts/start-8095.sh` | 中文 VITS + 英文 SAPI 兜底 |
| 8000 | 小智语音 WebSocket | `scripts/start-xiaozhi.sh` | 与云端 `tutorFlow.py` 同源 |
| 8003 | 小智 OTA / HTTP | 同上 | `POST /xiaozhi/ota/` |

## 常用命令

```bash
cd /e/xiaoban-dev
bash scripts/start-all.sh
bash scripts/status-all.sh
bash scripts/stop-all.sh
```

单项重启：`bash scripts/start-8092.sh` 等；日志在 `logs/`。

## 关键目录

- `workspace/` 开发副本（server / web / knowledge_base / firmware）
- `src/xiaozhi-server/` 小智语音服务源码（与云端逐文件哈希一致）
- `models/` ASR / VAD / TTS 模型
- `data/` 运行数据；**`data/remote-config.yaml` 与 `src/xiaozhi-server/data/.config.yaml` 含生产 API 密钥，勿外传**
- `logs/` 服务日志与验收证据
- `scripts/` 启停、配置生成、模拟设备、自检
- `baseline-ro/` 工作区只读基线

## 清理

见 `CLEANUP.md`：先停服务，再删 `C:\xiaoban-dev` junction，最后删本目录。

## 验收与限制

完整记录见工作区 `handoff\2026-11-28-local-environment.md`。要点：
- 本机已通过：225 题、9 项回归、调试鉴权/下发/字卡、OTA、WS 握手、模拟设备语音作答判分、15 秒空闲休眠。
- 未通过/未验证：真机（COM8 固件 Wi-Fi NVS 被禁用，设备未入网）；真机语音、字卡、唤醒、家长选课上机均无证据。
- 本机地址依赖当前 Wi-Fi `10.249.224.7`；换网络后重跑 `scripts/make-xiaozhi-config.py --lan <新IP> --asr sherpa` 并重启小智。
