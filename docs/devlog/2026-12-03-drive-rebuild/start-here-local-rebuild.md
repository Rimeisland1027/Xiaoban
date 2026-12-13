# 小伴本地重建手册

这套材料对应 2026 年 12 月 3 日的本地开发版。先读本页，再查 [Notion 知识库首页](https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff) 的 [03 操作手册](https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0) 和 [04 交付与证据](https://app.notion.com/p/4242eafc9ddc814e8966fa785da38688)。历史日志中的版本和地址可能已经变化。

## 下载与解压

现有启动脚本按 Windows、Git Bash 和 E 盘布局编写。最直接的办法是复用以下目录。改用其他盘符时，搜索脚本和模板中的 `E:/xiaoban-dev`、`/e/xiaoban-dev`、`E:/CosyVoice3`，以及 Git Bash 的安装路径，并一起调整。

| Drive 分类 | 文件和用途 |
| --- | --- |
| 01 后端与网页 | 后端归档解压到 `E:/xiaoban-dev`。保留 `workspace/`、`scripts/`、`src/` 和 `templates/` 结构。 |
| 02 固件 | 固件归档解压到 `E:/xiaoban-dev`。`firmware/xiaozhi` 是项目重建后的源码树，`workspace/firmware` 是项目补丁来源。 |
| 03 题库与教材 | 题库归档解压到 `E:/xiaoban-dev`。新建的 `knowledge-catalog.seed.db` 复制到 `E:/xiaoban-dev/data/knowledge-dev/knowledge.db`。三份教材 PDF 如需保留文档内相对链接，放到 `workspace/docs/textbooks`。 |
| 04 表格与申报 | 采购、参赛资料、审核意见、播报文案按原格式提供。 |
| 05 文档与交接 | 文档归档解压到 `E:/xiaoban-dev`。知识点、规范和交接位于 `workspace/docs` 与 `workspace/handoff`。 |
| 06 语音资源 | 两个归档解压到 `E:/`。语音归档只提供小伴适配文件、审听页面和索引。音频归档是已经生成的题目 WAV。 |

## 先恢复网页、题库和知识地图

在 PowerShell 中进入 `E:/xiaoban-dev`，建立新目录和 Python 3.12 虚拟环境。原机两套后端环境均为 Python 3.12.15。依赖文件是原机版本快照，包含按需启用的组件。安装整套语音前可先只装网页检查所需的包。

```powershell
Set-Location E:/xiaoban-dev
New-Item -ItemType Directory -Force data/knowledge-dev,data/cards,logs,run,src/xiaozhi-server/data | Out-Null
py -3.12 -m venv venvs/banxue
py -3.12 -m venv venvs/xiaozhi
& ./venvs/banxue/Scripts/python.exe -m pip install numpy pillow pypinyin PyYAML
```

将下载的知识点底库复制到 `data/knowledge-dev/knowledge.db`。已有学习库时，先备份并用新文件测试，避免覆盖个人档案。底库含 65 道已发布题目的知识点映射，学生、设备和学习历史为空。可从题库 JSON 重新生成底库及其映射。迁移命令为 `python workspace/server/knowledge_store.py migrate data/knowledge-dev/knowledge.db`，首次迁移前先用 `New-Item -ItemType File data/knowledge-dev/knowledge.db` 创建空文件。然后用 `knowledge_catalog.py --catalog <映射 JSON> --database <数据库路径>` 逐个发布 `workspace/knowledge_base/knowledge_*_p1.json`。

打开 Git Bash，分别运行 `bash scripts/start-8092.sh` 和 `bash scripts/start-gateway.sh`。在 PowerShell 运行 `powershell -ExecutionPolicy Bypass -File scripts/knowledge-service.ps1 start`。可先看家长页 `http://127.0.0.1:8088/xiaoban/` 和知识地图 `http://127.0.0.1:8088/xiaoban/knowledge.html`。要让单题列表和下发接口可用，在 `scripts/env-8092.sh` 设置新设备的 `XIAOBAN_DEBUG_DEVICE`，然后重启 8092。只验证列表时可暂填自定测试标识，真机下发时必须与设备实际标识一致。题目列表应有 632 道，语文全册增量题 407 道。

## 恢复语音与真机

1. 比对 `dependencies/banxue.txt`、`dependencies/xiaozhi.txt` 和小智项目的 `src/xiaozhi-server/requirements.txt` 安装语音所需依赖。Torch 按目标电脑的 CPU 或 CUDA 环境安装，依赖版本可参考原机清单。Windows 若没有 Opus，在 [Xiph Opus 官方源码](https://github.com/xiph/opus) 获取对应版本并生成 DLL，放到 `E:/xiaoban-dev/bin`，或添加到 PATH。布局和已有故障记录见归档的本机开发环境说明。
2. 将 `templates/xiaozhi-local.config.template.yaml` 复制到 `src/xiaozhi-server/data/.config.yaml`，将 `templates/llm.template.json` 复制到 `data/llm.json`。填入自己的模型服务凭据，按新电脑改局域网地址、字卡基址和模型目录。当前配置是 FunASR / SenseVoiceSmall、Silero VAD 与 CosyVoice3Local。外部插件或单独使用的模型服务按需配置。
3. 按下表下载模型与开源依赖，再运行桌面的 `start-xiaoban.cmd` 选 0。也可以从 Git Bash 运行 `bash scripts/start-all.sh --monitor`。预期监听 8088、8092、8095、8096、8000、8003。先验证网页，再验证设备。网络变化时检查设备 Wi‑Fi、8000 的语音地址、8003 的 OTA 地址及 8088 的字卡地址。
4. 真机知识记录使用新建的学生和设备绑定。在后端目录运行 `python workspace/server/knowledge_identity.py data/knowledge-dev/knowledge.db provision-guardian`，用新家长凭据通过项目的学生接口或管理流程建立学生，再用 `provision-device <guardian_id>` 创建同一账号下的设备凭据。用 `workspace/server/kg_bindings.py` 的 `add --help` 核对如何导入新设备令牌并发放证明。把新生成的绑定保存在 `data/knowledge-dev/bindings.json`，设备端使用同一份证明。完整操作与验收边界见 Notion 03 和知识图谱交接记录。

## 开源与模型出处

| 组件 | 出处和恢复位置 |
| --- | --- |
| 小智固件 | [78/xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)。项目源自 1.4.5，本包保留已重建的本地源码以复现实际改动。使用 ESP-IDF 5.4.1 和 ESP32-S3。由 IDF 组件管理器根据 `main/idf_component.yml`、`dependencies.lock` 安装依赖和唤醒资源。 |
| 小智服务端 | [xinnan-tech/xiaozhi-esp32-server](https://github.com/xinnan-tech/xiaozhi-esp32-server)。本包的 `src/xiaozhi-server` 是小伴适配版本，含发题、判题、字卡和知识地图桥接。复现时用包内版本。 |
| CosyVoice | [QwenAudio/CosyVoice 074ca6d](https://github.com/QwenAudio/CosyVoice/commit/074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc)。克隆到 `E:/CosyVoice3/CosyVoice3`，检出 `074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc`，执行 `git submodule update --init --recursive`，再覆盖小伴适配文件。用 Python 3.10 初始化 `E:/CosyVoice3/.venv310`，按归档内 Windows 依赖与约束安装。 |
| CosyVoice3 权重 | [Fun-CosyVoice3-0.5B-2512](https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512)，放在 `E:/CosyVoice3/CosyVoice3/pretrained_models/Fun-CosyVoice3-0.5B`。 |
| 语音识别权重 | [SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)，放在 `E:/xiaoban-dev/models/SenseVoiceSmall`。如果要恢复旧 8090 识别服务，再按原环境文档安装 Paraformer。 |
| Silero VAD | [snakers4/silero-vad](https://github.com/snakers4/silero-vad)，还原到 `E:/xiaoban-dev/models/snakers4_silero-vad`。该目录需有 `hubconf.py` 和 `src/`。 |

固件配置从 `firmware/xiaozhi/sdkconfig.template` 复制为 `sdkconfig`，核对新网络地址和板型。在 ESP-IDF 终端先 `idf.py reconfigure`，组件就绪后必要时再覆盖 `firmware/overrides/` 中的本地组件补丁，然后 `idf.py build`。构建后核对分区、镜像哈希和串口。按 Notion 03 的步骤处理烧录和回退。启动包只恢复本地开发环境。

## 已复核与仍需现场验证

已从独立临时目录解压并核对 632 道题。知识点底库从迁移脚本和题库映射重新生成，SQLite 完整性和外键检查通过，未带入学生、账号、设备、答题或会话。虚拟环境、模型和凭据在新机器上取得后，仍需验证整套语音服务、固件构建和真机。
