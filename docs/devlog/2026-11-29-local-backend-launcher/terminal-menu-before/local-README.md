# 小伴本机开发环境（E:\xiaoban-dev）

本目录是 2026-11-28 为「挑战杯 · 小伴伴学机器人」搭的**本机独立开发环境**，全部运行数据、源码副本、模型、虚拟环境和日志都收在这一个目录里（约 3.5 GiB）。
`C:\xiaoban-dev` 是指向本目录的 junction（目录联接），旧文档里的 C 盘路径因此仍然可用。

## 端口与服务

| 服务 | 端口 | 用途 |
| --- | --- | --- |
| 伴学 API | 8092 | 选课、出题、判分、字卡、调试 |
| 网页网关 | 8088 | 家长页、单题调试页以及伴学 API 反代 |
| 本地 CosyVoice3 | 8095 | 合成聊天、复习及调试语音，提供 /health |
| 小智语音 | 8000 / 8003 | 设备语音 WebSocket 和 OTA HTTP，均由同一进程提供 |

8090 与旧的 8095 WAV 服务用于历史兼容。旧 WAV 服务与 CosyVoice3 共用 8095。

## 启动、停止和监视

双击本目录的 **start-xiaoban.cmd**。四项服务就绪后，窗口会持续显示网页请求、伴学接口、设备连接、语音识别、播报、休眠和 CosyVoice3 合成活动。按 Ctrl+C 可关闭监视，后台服务继续运行。

在 Git Bash 中也可以直接运行：

~~~bash
cd /e/xiaoban-dev
bash scripts/start-all.sh --monitor
bash scripts/status-all.sh
bash scripts/stop-all.sh
~~~

省略 --monitor 时，服务就绪后返回终端。监视器默认略过成功的后台轮询。需要查看这些轮询时，运行：

~~~bash
./venvs/banxue/Scripts/python.exe -X utf8 -B scripts/xiaoban-monitor.py --all
~~~

家长页是 http://127.0.0.1:8088/xiaoban/，单题调试页是 http://127.0.0.1:8088/xiaoban/debug.html。CosyVoice3 首次启动会加载并预热模型，日志在 logs/cosyvoice3.log。小智逐条日志在 src/xiaozhi-server/tmp/server.log，其余服务日志在 logs/。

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

## 验收与当前状态

- 本地已验证网关与伴学 API、CosyVoice3 实时合成、小智 WebSocket 和 OTA，以及四路实时日志。
- COM8 已有圆屏显示和单题播报证据。最新版本的完整课时、真人口答和触控点选仍待真机验收。
- 详细记录见项目工作区 docs/devlog/2026-11-29-log.md。
