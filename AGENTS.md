# AGENTS.md — 开工规则（所有 agent 必读）

> **2026-12-18 目录已集中**：实体在 `E:\挑战杯`；本文件位于 `E:\挑战杯\workspace\AGENTS.md`，运行环境在 `E:\挑战杯\xiaoban-dev`，本地 TTS 在 `E:\挑战杯\CosyVoice3`，基础工具链（ESP-IDF `.espressif`、CPython 3.10/3.14、uv、pip/组件缓存）在 `E:\挑战杯\toolchains`。旧的 `C:\Users\Administrator\Desktop\挑战杯`、`E:\xiaoban-dev`、`E:\CosyVoice3`、`C:\Users\Administrator\.espressif`、`C:\Python314` 等保留为目录联接（不是快捷方式，不能删），文中旧路径与命令仍可用。总览看 `E:\挑战杯\00-项目总结.md`；本次迁移见 `docs/devlog/2026-12-18-workspace-consolidation/README.md`。

本仓库属于「挑战杯 · 小伴伴学机器人」。接手前按顺序完成下面三步，再动代码或线上。

## 1. 开工必读（Notion）

**动代码、动线上、动题库或语音之前，必须先查 Notion 与本地交接上的要求，不能凭记忆、惯例或上一轮结论开工。** 至少核对：Notion 00 / 01 / 02 最新页、当前主题对应的规范页（如「05 · 语音生成规范」「06 · 题目设计规范」）、`docs/devlog/` 下同主题最新交接文件。规范页与本地旧说法冲突时，以更新时间更晚的一方为准，并在汇报里写明依据。

1. **00 · 开工必读**：https://app.notion.com/p/4242eafc9ddc81a1a6afff866eb80568
   系统概况、工程位置、线上命令、操作边界。
2. **01 · 当前状态与交接**：https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c
   固件与线上服务的真实版本、待验证项、回滚位置。
3. **02 · 开发日志**最新一篇：https://app.notion.com/p/4242eafc9ddc81cfb21ef236a24d2640

本地对照：`docs/devlog/YYYY-MM-DD-log.md`，同主题交接在 `docs/devlog/<日期>-<主题>/README.md`。目录规范见 `docs/architecture/repository-map.md`。
知识库首页：https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff

## 2. 硬规则

- 核对目标设备、应用槽和回退镜像后，常规应用固件刷写可直接执行，无需再次确认。部署公网、改分区/启动槽、覆盖配置仍先说明影响并取得确认。
- **本地通过 ≠ 线上生效 ≠ 真机通过**，汇报时三者分开写。
- 每次改动先备份：线上 `/root/<日期>-<主题>/`，本地写进 `docs/devlog/`。
- 改完当天在 Notion「02 · 开发日志」补当天页，并在 `docs/devlog/` 留一份。
- 服务端改动要同步：`server/xiaoban_service.py` → `/opt/banxue/`；`voice/tutorFlow.py` → 小智服务 `core/handle/`。
- 固件改动先改工作区 `firmware/xiaozhi_tutor/boards/`，再同步到构建工程 `E:\xiaoban-dev\firmware\xiaozhi`。
- 本地与 GitHub 私有库同构：改完跑回归，再 `python tools/export_repo.py --dest <仓库克隆>`，在克隆里提交推送。排除项见 `docs/architecture/repository-map.md`。

## 3. 常用命令

```powershell
# 服务端回归
python -B -m unittest discover -s server -p test_tutor_handoff.py -v

# 部署 8092 / 重启小智语音
systemctl restart banxue-xiaoban
bash /root/restart_xiaozhi.sh

# 固件只刷应用槽 + 抓串口
idf.py -p COM8 app-flash
idf.py -p COM8 monitor
```

部署与回滚细节见 Notion「03 · 操作手册」：https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0
镜像、补丁与验收记录见「04 · 交付与证据」：https://app.notion.com/p/4242eafc9ddc814e8966fa785da38688
