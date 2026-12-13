# 本地工作区按标准整理 · 2026-12-13

## 做了什么

把本地工作区改成和私有仓库相同的结构、英文路径。之前只整理了仓库，这次本地也统一，其它 AI 拿到任意一边都能按同一套路径工作。

- 本地结构：`server/`（应用、测试、schema SQL、`fsrs_vendor`）、`voice/`（原 `firmware/xiaozhi_tutor/server/`，含音频缓存）、`patches/`、`deploy/`、`legacy/`、`firmware/xiaozhi_tutor/{boards,main}`、`firmware/wake_word`、`web/xiaoban`、`knowledge_base`（含 `source/`）、`tools`、`docs/{design,knowledge,questions,hardware,architecture,devlog}`。
- 根目录补齐：英文 `README.md` + 中文 `README.zh-CN.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`NOTICE`、`.gitignore`、`.gitattributes`、`requirements.txt`、`requirements-tools.txt`；`AGENTS.md` 的路径、COM 口和同步命令同步更新。
- 中文文件名改成英文：`小伴日志-YYYYMMDD.md` → `docs/devlog/YYYY-MM-DD-log.md`；`handoff/` → `docs/devlog/`；`docs/题目设计规范.md` → `docs/design/question-design-spec.md`；`语文三年级上册全册题目/01-第1单元.md` → `docs/questions/yuwen-g3s/01-unit1.md` 等，共 121 条改名。
- 归档里的 `before/`、`source/` 快照，以及教材 PDF、挑战杯官方文档保留原名或原样：它们是第三方或历史证据，不参与改名。
- 根目录杂物：删掉误建的 `CON`；`xiaoban_display.cc`、`xiaoban_writing.cc` 移入 `legacy/`；`文案清单01.tsv` 移入 `docs/design/copy-list.tsv`；`drafts/` 并入 `knowledge_base/source/`。

## 备份

- `work/2026-12-13-standardize/before-text-files.zip`：改动前 192 个文本文件。
- `work/2026-12-13-standardize/mapping2.json`：121 条改名记录（旧路径 → 新路径）。
- 可读版对照：`docs/devlog/MOVED-PATHS.md`。

## 兼容与交接渠道

- `handoff/` 只剩一个 `README.md` 指针，说明新位置和对照表；`docs/devlog/` 是新的交接渠道。
- 新交接写 `docs/devlog/<YYYY-MM-DD>-<topic>/README.md`，完成后加 `RESULT.md`；当天记录写 `docs/devlog/YYYY-MM-DD-log.md` 并登记到 `docs/devlog/INDEX.md`。
- 旧的 `handoff/...` 链接和 Notion 旧路径按 `docs/devlog/MOVED-PATHS.md` 换算。
- 遗留：`handoff/2026-12-13-review-boundary/start.log` 被其它进程占用删不掉，内容在 `docs/devlog/2026-12-13-review-boundary/start.log` 已有副本。

## 同步工具

- 新增 `tools/export_repo.py`：本地 → 仓库克隆的过滤复制，跳过 `work/`、`tmp/`、`build/`、`data/`、`workspace/`、音频缓存、`before/`、`source/`、教材、官方文档和二进制。
- `docs/architecture/repository-map.md` 重写为「本地与仓库同构」：列出 tracked 路径、本地独有路径、E 盘运行副本的同步关系、交接约定。
- 旧的 `work/rebuild_repo.py` 不再使用。

## Notion

目录规范页：https://app.notion.com/p/4352eafc9ddc8167ba35e3d8eba55a24

## 验证

| 项 | 结果 |
|---|---|
| 本地回归 | `python -B -m unittest discover -s server`：138 项通过（2 项音频缓存测试按设计跳过） |
| 路径解析 | `server/test_paths.py` 优先找 `voice/`，本地与仓库都通过 |
| 导出 | `python tools/export_repo.py --dest ../Xiaoban-repo`：448 个文件更新，无 bin/db/pdf/wav |
| 仓库 CI | 推送后自动运行 |

## 回退

- 文本文件：解压 `before-text-files.zip` 覆盖回原路径；目录移动按 `mapping2.json` 反向操作。
- 只回退某一个文件：按 `MOVED-PATHS.md` 找到旧路径，从 zip 里取。
