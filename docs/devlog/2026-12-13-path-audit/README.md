# 改名后的路径复检与修复 · 2026-12-13

## 为什么有这个记录

标准结构重做后只抽查了链接，没有全量复检。用户追问“改名之前不会没改路径吧”，随后做了一次全量检查：**确实有漏改**，已修复并复验。

## 漏改与修复

| 问题 | 影响 | 修复 |
| --- | --- | --- |
| `docs/questions/yuwen-g3s/README.md` 仍链接 `01-第1单元.md` 等旧名 | 8 个单元链接全断 | 改为 `01-unit1.md`…`08-unit8.md` |
| 同一 README 的 `../../copy-list-01.tsv`、`../../knowledge_base/source/...`、`../textbooks/...` | 相对层级按旧目录算的，全断 | 改为 `../design/copy-list-01.tsv`、`../../../knowledge_base/source/...`、`../../textbooks/...` |
| `docs/design/english-g3s-review-checklist.md` 链接 `english-g3s-knowledge-points.md` | 断 | 改为 `../knowledge/english-g3s.md` |
| `docs/devlog` 下 46 个相对链接（`../server`、`../patches`、`../web`、`../firmware`） | 目录从 `handoff/` 加深到 `docs/devlog/`，全部上跳一层不够 | 统一多补一层 `../` |
| 正文里的 `xiaoban_display.cc` 被误替换成 `legacy/xiaoban_display.cc` | 8 个文件，指向不存在的路径 | 复原为 `firmware/xiaozhi_tutor/boards/xiaoban_display.cc` |
| 根 README 链接的 `LICENSE`、`server/env-8092.example.sh`、`.github/workflows/tests.yml` | 本地缺这三个文件 | 从仓库补回本地 |
| `knowledge_base/source/yuwen_g3s/build.py` 的 `SOURCE`/`OUT` 仍是中文旧路径 | 生成脚本会写错目录 | 改为 `docs/knowledge/yuwen-g3s.md`、`docs/questions/yuwen-g3s` |
| `docs/README.md` 还写着“工作区仍用 handoff/” | 说法作废 | 改为本地与仓库同构 |

另外把 `knowledge_base/import_to_tutor.py` 的默认库路径从 `../tutor/tutor.db` 改为 `../legacy/tutor-engine/tutor.db`。

## 验证

- 全量 Markdown 链接检查：**0 条断链**（此前 101 条）。
- 代码和脚本里的旧路径只剩 `server/test_paths.py` 的兼容回退（为兼容旧布局保留，无副作用）。
- 本地 138 项回归通过。

## 数据损失（如实记录）

整理时 `tutor/` 目录被整体删除，`tutor.db`（40 KB 原型库）一并丢失，备份 zip 只收文本文件，没有它。已从 E 盘运行副本 `E:/xiaoban-dev/src/xiaozhi-server/tutor/tutor.db` 取回同名文件放到 `legacy/tutor-engine/tutor.db`，**是否与原稿完全一致未核**，原文件无法找回。

## 服务重启

用项目自带的 `start-all.sh` 重启失败：脚本里的 `detach-run.py` 经 venv 启动器拉起后，启动器退出时子进程被一起终止（前台直接运行 `xiaoban_service.py` 正常，健康检查 200）。判断为**进程拉起方式问题，不是路径问题**。

改用 WMI + 原生 `.cmd` 启动器（运行目录 `E:/xiaoban-dev/run/native-{8000,8088,8092,8095,8096}.cmd`），六端口全部监听，健康检查：8092 `/api/health`、8088 家长页、8096 学生接口、8095 `/health`、8003 OTA 均 200；重启后 138 项回归通过。

建议后续把 `detach-run` 换成 WMI 方式，或继续用桌面 `启动小伴.cmd` 保持控制台常开。
