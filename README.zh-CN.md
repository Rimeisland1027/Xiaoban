# 小伴伴学机器人

面向小学生的口头伴学机器人。设备是 ESP32-S3 + 360×360 圆屏；家长在网页上选课，孩子唤醒设备说「开始复习」，小伴按题型收音、判分、追问，答完把结果写进个人知识星图，并据此安排下一次复习。

英文版说明见 [`README.md`](README.md)。本仓库是私有仓库，保存源码、题库、文档和开发交接；教材 PDF、固件镜像、模型权重、学生答题库不在仓库里。

## 组成

| 目录 | 内容 |
| --- | --- |
| `server/` | 判题与题库服务（8092）、知识星图与复习排课（8096）、网关（8088）、回归测试 |
| `voice/` | 语音端的伴学模块：对话流程、知识桥接、语义完整性、休眠处理 |
| `patches/` | 语音端与固件的改动补丁 |
| `firmware/xiaozhi_tutor/` | 上游 xiaozhi-esp32 的板级代码：圆屏、阅读分页、字卡、触摸、Wi-Fi |
| `firmware/wake_word/` | 唤醒词检测与分区表 |
| `web/xiaoban/` | 家长选课、单题练习、知识星图、知识树 |
| `knowledge_base/` | 题库：三上 844 道、六下 541 道，共 1385 道 |
| `tools/` | 题库构建、题目音频、VAD/ASR 回放、唤醒模型检查 |
| `deploy/` | systemd 与 nginx 配置 |
| `legacy/` | 已被替代的原型和旧入口，仅供查阅 |
| `docs/` | 设计说明、命题规则、知识点拆分、开发日志（`docs/devlog/`） |

## 自研与底座

设备侧基于两个 MIT 开源项目：xiaozhi-esp32（固件框架、音频链路、协议、LVGL）和 xiaozhi-esp32-server（VAD/ASR/TTS、会话、大模型对话）。伴学这一层为自研：题库与判分、分题型收音与语义完整性、伴学流程、知识星图与复习排课、圆屏交互、家长端网页。

边界、改动清单和对外表述见 [`docs/architecture/boundaries.md`](docs/architecture/boundaries.md)，上游声明见 [`NOTICE`](NOTICE)。

## 快速开始

```bash
python -m pip install -r requirements.txt
python -B -m unittest discover -s server -v
```

判题服务需要的环境变量见 [`server/env-8092.example.sh`](server/env-8092.example.sh)。语音端和固件都基于上游工程，本仓库只放改动与板级源码，还原步骤见 `docs/architecture/boundaries.md`。

### 本机演示前检查

在配好环境的 Windows 演示机上，双击桌面「启动小伴」，按 **0** 开启或补齐服务，按 **3** 可单独检查。菜单会检查判题、网页课程、学习记录、语音合成、语音服务、设备地址和本机发现签名。加载语音模型时请等待检查结束。按 **2** 看日志，**Q** 退出菜单并保留服务，**1** 关闭本机服务。

检查通过后，在[家长页](http://127.0.0.1:8088/xiaoban/)选课。让设备与电脑连入同一热点，下拉查看延迟，再呼叫小伴。本机检查无法代替设备连通和真人口答测试。

维护入口时，把 `tools/xiaoban_console.py` 安装为本机 `scripts/xiaoban-console.py`，并将 `tools/xiaoban_services.ps1` 放入同一目录。两者依赖本机已有的 `run_service.py`、`cosyvoice3-service.ps1`、`xiaoban-monitor.py`、模型和设备绑定。不要把运行配置、绑定文件或语音缓存上传到仓库。

```powershell
python -B -m unittest tools.test_wifi_layout tools.test_xiaoban_console
```

## 数据与隐私

题库参照人教版教材编写，仅用于本项目教学与演示；教材原文与 PDF、模型权重、学生答题记录不随仓库分发。调试口令、设备 ID 和服务器凭据使用占位符或环境变量。

## 许可

本仓库代码以 Apache-2.0 发布（见 [`LICENSE`](LICENSE)）；基于上游 MIT 项目的部分仍遵循原许可，见 [`NOTICE`](NOTICE)。
