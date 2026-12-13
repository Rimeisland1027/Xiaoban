# 仓库标准结构重做 · 2026-12-13

## 做了什么

按标准仓库结构和英文路径重做私有库 `Rimeisland1027/Xiaoban`。工作区保持原样（`docs/devlog/`、`firmware/xiaozhi_tutor/server/` 等旧路径不变），仓库是干净的镜像，两者用 `docs/architecture/repository-map.md` 对照。

- 提交 `2dcbe05`：重组结构、英文路径、新增仓库文档。
- 提交随后一条：补充 CI 位置与测试路径说明。

## 新结构

```
README.md / README.zh-CN.md / CHANGELOG.md / CONTRIBUTING.md
NOTICE / LICENSE / AGENTS.md
.gitignore / .gitattributes / requirements.txt / requirements-tools.txt
server/        判题、知识、网关、测试、fsrs_vendor、schema SQL（保留在 server/ 因为 knowledge_store 按同目录读取）
voice/         语音端伴学模块（原 firmware/xiaozhi_tutor/server/*.py）
patches/       语音端与固件补丁（原 server/*.patch）
deploy/        systemd、nginx（原 server/*.service|conf），以及 ci-tests.yml
legacy/        bi_service v1/v2、旧 setup 脚本、旧 tutorFlow、重复的 tutor.py、tutor-engine 原型
firmware/      xiaozhi_tutor/boards、main；wake_word（原 xiaozhi_wake_xiaoban）
web/xiaoban/   网页
knowledge_base/ 题库、配图、source/yuwen_g3s（全库审计测试的源稿）
tools/         音频、VAD/ASR 回放、唤醒模型
docs/          design/、knowledge/、questions/yuwen-g3s/、hardware/、architecture/、devlog/
```

文件名全部改成英文；`docs/devlog/` 的内容保留中文（工作记录）。`docs/devlog/INDEX.md` 是日志索引。

## 验证

- 仓库内跑全量回归：`138 项，OK（2 项跳过）`。跳过的是 `invite_audio`、`reading_hints` 两项依赖生成音频缓存的测试，缓存不进仓库，有缓存时照常运行。
- 工作区回归：`138 项，OK`（缓存齐全，两项照跑）。
- 两处都通过，说明测试已经与目录布局解耦：新增 `server/test_paths.py`，测试通过它解析语音模块，工作区找 `firmware/xiaozhi_tutor/server/`，仓库找 `voice/`。
- 远端核对：私有库、顶层结构与上面一致、无中文路径、无 bin/db/pdf/wav。
- 凭据扫描：无 `sk-`、无口令、无私钥。

## 改动过的源码

- `server/test_*.py`（12 个文件）：改用 `test_paths`，不再硬编码 `firmware/xiaozhi_tutor/server/`。
- `server/test_paths.py`：新增，解析布局差异。
- `server/test_invite_audio.py`、`server/test_reading_hints.py`：缓存不存在时 `skipTest`。
- 其余业务代码未改。

## CI（已补上）

用户执行 `gh auth refresh -s workflow` 后，token 有了 `workflow` 权限。`.github/workflows/tests.yml` 已推送（`271a1bb`），首次运行 35 秒通过；随后把 `actions/checkout`、`actions/setup-python` 升到 v5 / v6（`3d52a70`），再次运行 30 秒通过。

工作流在 `ubuntu-latest` 上用 Python 3.12 跑 `python -B -m unittest discover -s server -v`，环境变量与本地一致（题库、拼音表、临时库和卡片目录都指向仓库内路径）。

## 回退

- 仓库回到重组前：`git revert 2dcbe05`（会恢复旧目录结构）。
- 工作区没有动，无需回退。
- 重建脚本在 `work/rebuild_repo.py`，改动工作区后可重跑；脚本会清空仓库工作树（保留 `.git`）再按映射复制，并做路径替换与凭据清洗。

## 关联

- 仓库地址：https://github.com/Rimeisland1027/Xiaoban
- 映射表：`docs/architecture/repository-map.md`
- 边界说明：`docs/architecture/boundaries.md`
- Notion：01 当前状态、02 开发日志 12-13
