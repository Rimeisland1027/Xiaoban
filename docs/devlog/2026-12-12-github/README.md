# GitHub 仓库评估 · 2026-12-12 22:30

## 结论

**能上，而且已经有一个私有仓库；但当前工作区不能整目录推上去。**

- 已有仓库：`Rimeisland1027/Xiaoban`，私有。2026-12-06 创建，默认分支 `main`，License 为 Apache-2.0。**里面只有 `LICENSE` 和一个 120 字节的 `README.md`，一个 Initial commit，没有代码。** 最后一次推送是 12-08。
- 本机能力：`git 2.56.0`、`gh 2.103.3`，`gh` 已登录 `Rimeisland1027`，token 有 `repo` 权限，可以直接推。
- 本机工作区：**不是 git 仓库**，没有 `.gitignore`，约 960 MB。

所以不是「能不能建仓库」的问题，而是「先清理、再决定公开范围」。建议分两档：

| 方案 | 放什么 | 体积 | 风险 | 建议 |
|---|---|---|---|---|
| 私有库（推荐） | 工程代码、题库、自有文档、交接摘要 | 约 20–30 MB | 低，但仍不能放密钥和学生数据 | 可以做 |
| 公开库 | 只放自有代码和固件源码 | 约 2–3 MB | 题库和教材有版权风险；赛前公开需确认 | 先确认再动 |

## 直接整目录推会带出去的东西

### 1. 真实密钥（必须先剔除）

| 文件 | 内容 |
|---|---|
| `docs/devlog/2026-12-03-yuwen-full-integration/xiaoban-dev__src__xiaozhi-server__data__.config.yaml` | 真实 DeepSeek key（值已省略）、天气插件 key（值已省略），以及大量上游示例 key 占位 |
| `docs/devlog/2026-12-03-yuwen-integration/runtime/env-8092.sh.before` | 本机调试 token、设备 ID |
| `docs/devlog/2026-12-03-math-and-launcher/env-8092.sh` | 同上 |
| `docs/devlog/2026-12-03-reading-type/env-8092.sh.before-card-url` | 同上 |
| `docs/devlog/2026-12-04-wifi-keyboard-layout/before/Notion-00.md` | 公网服务器 IP、SSH 密钥路径 |
| `docs/devlog/*/serial_boot*.log`、`docs/devlog/2026-11-28-local-migration/firmware-dev/sdkconfig.orig` 等 | 内网地址、设备信息 |

上面的扫描**不完整**（736 个文件扫过，220 个因体积、编码或排除规则跳过），提交前要用同一份清单在干净副本上重新扫一遍。密钥一旦进过 git 历史，后删也算泄露，需要吊销重发。

### 2. 学生答题库（个人数据）

`docs/devlog/` 下有多个真实学习库副本：`2026-12-03-debug-recording/knowledge.before-v4.db`、`2026-12-03-math-and-launcher/knowledge.before-math.db`、`2026-12-04-english-live/before/knowledge.db`、`2026-12-07-g6x-knowledge-star-map/*.db`、`2026-12-12-progress/before/*.db`、`2026-12-12-star/before.db` 等。`tutor/tutor.db`（40 KB）用途未核，入库前要确认。

这些是未成年人的学习记录，私有库也不建议放；要放就放空 schema。

### 3. 教材与课标 PDF（版权）

- `docs/textbooks/` 下 3 本人教版教材 PDF（数学三上 30 MB、语文三上 13 MB、英语三上 9 MB）。
- `work/yuwen_full/课程标准2025修订.pdf`（47 MB）。
- 题库按教材编写（06 规范里写明来源）。**公开库不要放教材 PDF 和题库。**

### 4. 体积

- 工作区 960 MB：`work/` 494 MB、`docs/devlog/` 298 MB、`tmp/` 64 MB、`docs/` 57 MB、`firmware/` 31 MB、`knowledge_base/` 8.2 MB、`web/` 5.8 MB。
- 单文件最大 70 MB（`work/drive-rebuild-20261203/06-题目音频缓存.zip`），另有 20 多个 5–6 MB 固件镜像、`work/xiaoban-glass-sample/node_modules/`、两个 Chrome 用户目录（含 cookie）。
- GitHub 单文件 100 MB 硬限制，仓库建议控制在 1 GB 内。镜像走 Releases 或留在本机，不进 git 历史；进了再删也要重写历史。

### 5. 上游许可

- 固件构建工程 `E:/xiaoban-dev/firmware/xiaozhi/LICENSE` 是 **MIT**（Copyright 2024 Xiaoxia，xiaozhi-esp32）。wifi 板级和语音链路都建立在这个工程上。
- 语音端运行目录 `E:/xiaoban-dev/src/xiaozhi-server` **没有 LICENSE 文件**。它是上游服务端项目的改动副本，收录进仓库前要补 NOTICE 并保留上游声明。
- 仓库当前选的是 Apache-2.0。MIT 与 Apache-2.0 兼容，但要在 NOTICE 里写清哪部分是 MIT 上游代码、哪部分是本项目改动。

## 建议的仓库结构

```
Xiaoban/
  README.md                  # 项目说明、演示入口
  AGENTS.md                  # 开工规则
  NOTICE                     # 上游 MIT 声明、题库与教材来源说明
  .gitignore
  config.example.*           # 配置模板，不含密钥
  server/                    # 8092 判题、知识星图、网关、题库加载
  knowledge_base/            # 题库 JSON（公开库删）
  firmware/xiaozhi_tutor/    # 板级源码 + tutorFlow.py（删 *.bin）
  voice/patches/             # 语音端补丁（patches/smart-turn.patch 等），不整份拷贝
  tools/                     # 题库构建、音频、VAD 回放脚本
  web/xiaoban/               # 家长页、星图、知识树、单题页
  docs/*.md                  # 自写文档（删 PDF）
  docs/devlog/README.md          # 交接索引 + 精选摘要（不放二进制、音频、数据库）
```

## 操作步骤（如果决定做）

1. 在桌面另建干净副本，例如 `Xiaoban-repo/`，**不要**在 960 MB 的工作区里直接 `git init`。
2. 按白名单复制：`server/`、`knowledge_base/`（仅私有）、`firmware/xiaozhi_tutor/`（去掉 `*.bin`）、`tools/`、`web/xiaoban/`、`docs/*.md`、`docs/devlog/*.md` 与各目录 `README.md`、`AGENTS.md`、`README.md`。
3. 排除：`work/`、`tmp/`、`build/`、`workspace/`、`.claude/`、`.infinite-canvas/`、`__pycache__/`、`node_modules/`、`*.bin`、`*.db`、`*.pdf`、`*.wav`、Chrome 配置目录、所有 `env-*.sh`、`*.config.yaml`、`bindings.json`、`llm.json`。
4. 写 `.gitignore`，把上面这些规则固化，防止以后误提交。
5. 在副本上重跑密钥与个人数据扫描，确认零命中。
6. `git init` → `git remote add origin https://github.com/Rimeisland1027/Xiaoban.git` → 首次提交 → `git push -u origin main`。
7. 以后按 AGENTS.md：改前备份到 `docs/devlog/`，当天提交；二进制和证据留在本机。

## 风险与待确认

- **挑战杯赛前是否允许公开仓库**，以及学校或团队对开源的要求，没有查到明确规定，需要用户确认。
- 私有库也可能被误设为公开。GitHub 的 push protection 对私有库需要付费的 Advanced Security，免费方案只能靠提交前扫描。
- 如果先用了 Git LFS 再改成普通提交，历史里会留下 LFS 指针，清理要重写历史。
- 本轮的扫描不完整（见上），清单是下限，不是全量。

## 评估时做了什么（2026-12-12）

- 查了仓库状态、`gh` 登录、本机 git、工作区体积、大文件、密钥与数据库分布、上游许可证。
- 当时没有初始化 git、没有推送、没有删除任何文件。

## 执行结果（2026-12-13 13:40）

- 在桌面另建干净副本 `Xiaoban-repo`，从远端克隆后按白名单复制，提交 `619bd92` 推到 `Rimeisland1027/Xiaoban` 的 `main`。仓库仍是私有，Apache-2.0。
- 入库 476 个文件、约 19 MB：`server/`、`knowledge_base/`（题库与配图）、`web/xiaoban/`、`firmware/xiaozhi_tutor/` 的 boards/main/server 源码、`firmware/xiaozhi_wake_xiaoban/` 源码、`tools/`、`tutor/*.py`、`docs/*.md`、`docs/devlog/*.md`、根目录文档。
- 新增 `README.md`、`NOTICE`、`.gitignore`、`docs/技术边界.md`、`server/env-8092.example.sh`。
- 排除：教材与课标 PDF、固件镜像、模型权重、音频缓存、学生答题库、`work/`、`tmp/`、Chrome 配置、`node_modules`。
- 清理三处凭据：`2026-11-22-handoff.md` 的服务器 root 口令、`2026-11-28-local-environment.md` 的本机调试口令、`2026-12-12-github/README.md` 里的 key 前缀。清理后重扫，无 `sk-`、无口令、无私钥。
- 远端另有一条 `cursor/peripheral-v02-p0-a1de` 分支，不是本轮推的，未动。
- 仓库地址：https://github.com/Rimeisland1027/Xiaoban
