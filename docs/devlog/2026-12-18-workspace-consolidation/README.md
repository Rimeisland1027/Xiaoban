# 工作区与电脑散落内容集中到 E:\挑战杯（2026-12-18）

## 做了什么

用户要求总结整个小伴项目，并把散落在电脑上的项目内容全部归集到 `E:\挑战杯`。这是一次目录整理，没有改代码、题库、学生数据、设备固件、Notion 线上配置或公网部署。

最终总目录：

- `E:\挑战杯\00-项目总结.md`：基于 Notion 00/01/02 最新页、本地 README 和 12-17 前交接的完整项目总结。
- `E:\挑战杯\01-迁移报告.md`：来源、去向、数量、校验和回退说明。
- `E:\挑战杯\workspace\`：原 `C:\Users\Administrator\Desktop\挑战杯`，主工作区 27,225 个文件。
- `E:\挑战杯\Xiaoban-repo\`：原桌面私有库镜像，763 个文件；本轮开始时 HEAD 为 `fa7ddf9`（12-15），12-17 业务源码仍未同步；本日仅追加迁移交接文档提交。
- `E:\挑战杯\xiaoban-dev\`：原 `E:\xiaoban-dev` 本机运行环境 78,776 个文件。
- `E:\挑战杯\CosyVoice3\`：原 `E:\CosyVoice3` 本地 TTS 环境 65,911 个文件。
- `E:\挑战杯\deliverables\desktop\`：桌面 8 个小伴文件（申报书多版本、综述、介绍视频、旧调试页、旧启动脚本等）。
- `E:\挑战杯\video\`：FableCut 工程数据（含 10 个媒体与完整句子标记清单）与剪映 3 个相关草稿。
- `E:\挑战杯\archive\`：6 个历史备份 + 旧 ESP 环境/上游克隆 + AI-Cache + 55 个 `%TEMP%` 临时项目 + `C:\opt\banxue`/AppData 小伴状态 + 微信附件副本 17 份 + Codex 项目记忆副本 17 份。

合计归集约 34.35 GiB、241,306 个文件（含从应用管理区复制出的 34 个小文件，其原件仍在应用）。

## 迁移方法与校验

- 10 个同卷目录：`os.rename` 原子改名；迁移前后文件数/字节一致。
- 65 个跨盘目录（10 个主要目录 + 55 个临时目录）：先逐文件 SHA-256 建清单 → robocopy `/E /COPY:DAT /XJ` → 对目标重算全量 SHA-256 → 完全一致后改名清理源目录。清单在 `E:\挑战杯\migration\manifests\`，日志在 `move-log.jsonl`。
- 28 个单文件迁移、34 个应用内副本都逐文件 SHA-256 一致。4 处清理源副本时的只读属性错误已用清除只读后删除解决；迁移最终无未解决错误。
- 旧路径保留 20 个新 compatibility junction：原桌面两目录、`E:\xiaoban-dev`、`E:\CosyVoice3`、`E:\AI-Cache`、原 E 盘各备份、`D:\esp-idf`、`D:\xiaozhi-esp32-ai-robot`、`D:\FableCut\data`、3 个剪映草稿、`C:\opt\banxue`、AppData 小伴。原有 `C:\xiaoban-dev`、`C:\esp` 仍可用。`%TEMP%` 的 55 个联接已删除，不留旧路径，内容在 `archive\machine-temp`。
- 微信附件与 Codex 记忆为**只复制**：保留原件/聊天记录/应用状态，项目副本在 `archive\inbox\wechat`、`archive\agent-history\codex`。

## 验证

- 迁移后从新路径 `E:\挑战杯\workspace` 跑 `server` 回归：**184 项 OK**；`tools.test_wifi_layout tools.test_xiaoban_console`：**6 项 OK**；日志在 `E:\挑战杯\migration\logs\`。
- 用 `E:\xiaoban-dev\scripts\xiaoban_services.ps1 -Action start` 真实启动成功：8092、8096、8088、8095、8000/8003 均监听；8092 `/api/health`、8095 `/health`、8088 家长页/星图/知识树、8000 `/`、8003 `/xiaozhi/ota/` 均 200。随后 `-Action stop`，全部停止，恢复迁移前状态；未刷机、未部署公网。
- 迁移后 `workspace/server/xiaoban_service.py` 与运行副本 `xiaoban-dev/workspace/server/xiaoban_service.py` 哈希一致；`workspace/voice/asr_base.py` 与语音端运行副本一致。
- Git 镜像原有未跟踪的 `docs/devlog/小伴开发日志合集.md` 未动；本轮仅将迁移交接的 4 个文档文件提交并推送到 `origin/main`，未导出/推送 12-17 业务源码。

## 数据现状（只读核对，供下一位接手）

- 六下 43 课时、541 题（语 177、数 200、英有效 164；英语原始 169 含 5 道 excluded）；三上全册 619（语 407/英 108/数 104）+ 旧第一单元 225 = 844，旧单元文件仍在。
- `knowledge-dev/knowledge.db`：337 点、717 映射、5 关系。12-16 交接说旧学生记录已清空，但 12-18 只读查看 `kg_user_knowledge=6`、`kg_review_event=15`、`kg_review_record=15`、`kg_review_session=12` 等已有少量非零值；可能来自之后的本地测试/使用。本次未改库，不能再说「当前全空」。
- 12-17 两个改动边界仍成立：本机 184 项通过、运行副本同步；未部署公网、未刷机、未推 GitHub、未真人/真机复验；设备最近仍为 COM8 `ota_0` 的 12-16 `idle-face.bin`。
- 本轮对跟踪文件只加了本交接（以及 `AGENTS.md` 顶部位置说明、`INDEX.md` 两行、`2026-12-18-log.md`）；未动业务源码/题库/语音。这 4 个文档文件已单独提交到 `Xiaoban-repo` 并推送；业务源码的同步仍按 12-17 交接保留待办。

## 依据

- Notion 00 https://app.notion.com/p/4242eafc9ddc81a1a6afff866eb80568
- Notion 01 https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c（页面更新时间 2026-12-17）
- Notion 02 https://app.notion.com/p/4242eafc9ddc81cfb21ef236a24d2640 最新篇「小伴开发日志｜2026-12-17」
- 本地完整证据：`E:\挑战杯\migration\`、`E:\挑战杯\01-迁移报告.md`。
