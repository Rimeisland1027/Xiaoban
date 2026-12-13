# 小伴伴学机器人

面向小学生的口头伴学机器人。设备是 ESP32-S3 + 360×360 圆屏，家长在网页上选课，孩子唤醒设备后说「开始复习」，小伴按题型收音、判分、追问，答完把结果写进知识星图，并据此安排下一次复习。

本仓库是**私有仓库**，保存项目源码、题库、文档和开发交接。教材 PDF、固件镜像、模型权重、学生答题库不在这里。

## 组成

| 部分 | 位置 | 说明 |
| --- | --- | --- |
| 设备固件（板级） | `firmware/xiaozhi_tutor/boards/` | 圆屏场景、阅读分区与翻页、字卡、加粗、触摸、Wi-Fi 配网 |
| 语音服务改动 | `firmware/xiaozhi_tutor/server/`、`server/*.patch` | 伴学对话流程、分题型收音、知识桥接、古诗带背 |
| 判题与题库服务（8092） | `server/` | 出题、判分、字卡渲染、单题调试、复习进度 |
| 知识星图与复习排课（8096） | `server/knowledge_*.py` | 知识点、掌握度、FSRS 复习计划、个人星图 |
| 网关与网页（8088） | `web/xiaoban/`、`server/local_gateway.py` | 家长选课、单题练习、知识星图、知识树 |
| 题库 | `knowledge_base/` | 三上 844 道、六下 541 道，共 1385 道 |
| 工具 | `tools/` | 题库构建、题目音频、VAD 回放、唤醒模型检查 |
| 开发交接 | `handoff/` | 每日日志、专题交接、回退说明（只保留 Markdown） |

## 自研与底座

本项目的设备侧建立在两个 MIT 开源项目之上：

- [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)：ESP32 固件框架、音频链路、WebSocket 协议、LVGL 显示。
- [xiaozhi-esp32-server](https://github.com/xinnan-tech/xiaozhi-esp32-server)：VAD / ASR / TTS、会话管理、大模型对话。

**伴学这一层是本项目自研**：题库与判分规则、分题型收音策略（首次开口 / 句中停顿 / 最长回答分开计时，语义完整性本地判断）、伴学对话流程、知识星图与复习排课、圆屏阅读与字卡、家长端网页。

改动清单、代码行数和对外表述见 [`docs/技术边界.md`](docs/技术边界.md)；上游版权声明见 [`NOTICE`](NOTICE)。

## 本机运行

小伴在本机以六个常驻服务运行（端口只是当前约定）：

| 端口 | 服务 |
| --- | --- |
| 8000 / 8003 | 语音服务（WebSocket / OTA） |
| 8088 | 网关与网页 |
| 8092 | 判题与题库服务 |
| 8095 | 本地 TTS |
| 8096 | 知识星图与复习排课 |

判题服务的环境变量示例见 [`server/env-8092.example.sh`](server/env-8092.example.sh)。语音服务来自上游项目的运行目录，本仓库只保存它的改动补丁（`server/xiaozhi-*.patch`、`server/smart-turn.patch`）。运行目录、绝对路径和启动脚本与具体机器绑定，不随仓库分发。

## 验证

```bash
# 服务端回归（需要带 pypinyin 的 Python 环境）
python -B -m unittest discover -s server -v

# 只跑伴学交接相关
python -B -m unittest discover -s server -p test_tutor_handoff.py -v

# 数学判分冒烟
python -B tools/math_smoke.py
```

## 数据与隐私

- 题库参照人教版教材编写，**仅用于本项目教学与演示**；教材原文和 PDF 不随仓库分发。
- 学生答题记录保存在本机数据库，**不进仓库**。
- ASR / VAD / TTS 模型权重**不进仓库**。
- 配置里的调试口令、设备 ID、服务器凭据使用占位符或环境变量，真实值只留在本机。

## 状态与交接

- 当前能用的功能、待验收项和回退位置，以 Notion「01 · 当前状态与交接」为准；每天的过程写在「02 · 开发日志」。
- 仓库内 `handoff/` 是同一天的本地留档，含专题交接、证据说明和回退步骤；内部地址仅作开发记录，仓库保持私有。

## 许可

本仓库代码以 Apache-2.0 发布（见 [`LICENSE`](LICENSE)），其中基于上游 MIT 项目的部分仍遵循其原许可，见 [`NOTICE`](NOTICE)。
