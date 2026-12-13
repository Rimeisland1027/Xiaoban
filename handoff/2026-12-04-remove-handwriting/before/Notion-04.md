Here is the result of "fetch" for the Page with URL https://app.notion.com/p/4242eafc9ddc814e8966fa785da38688 as of 2026-12-04T02:35:12.316Z:
<page url="https://app.notion.com/p/4242eafc9ddc814e8966fa785da38688">
<ancestor-path>
<parent-database url="https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff" title="挑战杯 · 小伴伴学机器人｜知识库首页"/>
</ancestor-path>
<properties>
{"title":"04 · 交付与证据"}
</properties>
<iconMetadata>null</iconMetadata>
<content>
## 本地重建交付 · 12 月 3 日

已归档小伴本地重建材料，共 25 个文件，分后端与网页、固件、题库与教材、表格与申报、文档与交接、语音资源六类。重建手册给出环境依赖、开源出处、模型下载路径和配置方法。当前归档不含模型权重、运行凭据和学生记录。从独立临时目录解压后，家长页、632 道可选题及空学生列表均通过本机请求验证；无学生数据的知识点底库含 65 道已映射题。新机安装语音依赖及真机整套验收待完成。[Drive 重建目录](https://drive.google.com/drive/folders/1Tm-DsGEGe_-3lWHW1Va0h_eCLwKzMQ7C) · [本地重建手册](https://docs.google.com/document/d/1VavoNFAs5Y2PhX7Z9XQdQE0m5yxSIXzm/edit?usp=drivesdk&ouid=103703505722618727773&rtpof=true&sd=true)。

## 当前交付与证据索引

| 日期与项目 | 证据及位置 | 验收范围 |
| --- | --- | --- |
| 12 月 4 日 · 触屏配网与手写固件（LVGL 修复与烧录） | <code>E:/xiaoban-dev/firmware/xiaozhi/build/xiaozhi.bin</code>，5,337,920 字节，SHA-256 <code>DE144EF6FB749CB15092AFAFDA1801FE10EC9569C8E905E509F0C59701801F28</code>（<code>xiaozhi.elf</code> SHA-256 <code>5fafc1b97758ddaaa3a1a4b8e7e4d023805cd9bb9a84ada6560bcf94db396b88</code>）。修复前源码与构建备份在 <code>handoff/2026-12-04-lvgl-flag-fix/before/</code>，旧应用镜像备份在 <code>handoff/2026-12-04-touch-wifi-handwriting/before/build/xiaozhi.bin</code>（SHA-256 <code>05b7b557a89b01f3667d383d8455cc1814e5e9d1217611284a88376a7ea7f898</code>）。20 秒串口启动日志在 <code>handoff/2026-12-04-lvgl-flag-fix/serial_boot_com9.log</code>。 | 本地固件编译 0 错误，<code>server/</code> 回归 71 项通过。真机 COM9（MAC <code>1c:29:04:36:66:80</code>）<code>ota_0</code> 烧录并校验通过，串口确认 UI、CST816 触摸、MultiNet 唤醒与 <code>STATE: idle</code> 就绪（无 panic）；因本机服务未启动 OTA 超时，触屏配网、手写页实测及公网部署待完成。 |
| 12 月 3 日 · 知识地图 | <code>handoff/2026-12-03-t06-t07/README.md</code> 有界面与接入记录。个人记录库在 <code>E:/xiaoban-dev/data/knowledge-dev/knowledge.db</code>。真机题号 <code>MA-G3S-U1-L01-P1-M1-Q4</code> 答对，<code>MA-G3S-U1-L01-P1-M2-Q3</code> 答错。 | 两道真机单题均已入库并生成个人知识点状态。正式整课待验收。 |
| 12 月 3 日 · 语文全册与语音 | 运行题库 <code>knowledge_base/yuwen_g3s_full.json</code>。试听页 <code>E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/review.html</code>，音频可按同目录 <code>review_index.tsv</code> 查找。检查记录和回退文件在 <code>handoff/2026-12-03-tts-onset-fix/</code>。 | 本机 407 道均有音频。全量人工试听待完成。 |
| 12 月 3 日 · 单题练习入口与文字 | 局域网修改备份在 <code>handoff/2026-12-03-debug-lan/</code>。17 道显示去重的修改前题库和运行副本在 <code>handoff/2026-12-03-yuwen-screen-repeat/</code>。 | 本机与局域网地址已从本机验证，题库测试通过。其他设备和最新圆屏显示待复测。 |
| 12 月 2 日 · 重建固件 | <code>E:/xiaoban-dev/firmware/xiaozhi/build/xiaozhi.bin</code>，5,315,296 字节。SHA-256 <code>05b7b557a89b01f3667d383d8455cc1814e5e9d1217611284a88376a7ea7f898</code>。刷写与回退记录在 <code>handoff/小伴固件-重建与编译-20261202.md</code> 末尾。 | 已复核本机文件哈希。交接与刷写记录记载 COM8 的 <code>ota_0</code> 写入已通过校验，串口验证拼音唤醒命中。 |

当天完整验收情况见 <mention url="https://app.notion.com/p/42b2eafc9ddc8190897eef2f5a28ed31">小伴开发日志｜2026-12-03</mention>。12 月 3 日的改动未部署公网。

## 历史镜像、补丁与验收记录

## 11-28 圆屏排版与收音时序

- COM8 的 <code>ota_0</code>，<code>xiaoban-round-ui-localdev-20261128.bin</code>，5,311,680 字节。SHA-256 <code>1bb3fbe06a9e134227f88ee871af940e8af7b5cd2f62e592b381178ecc5bdc0b</code>。
- 刷前 <code>ota_0</code> 完整读回 <code>E:/挑战杯-圆屏排版备份-2026-11-28/ota_0-before.bin</code>，SHA-256 <code>c7ff2eca479822bfc6867301544f246e2c224435ef4650b5cdd98fe80d4ea38d</code>。
- 串口 <code>work/round_ui_typography_serial_20261128.log</code>。三题均在朗读排空后发出首帧答题音频，认读“坝”渲染了 2,437 个灰阶过渡边缘像素。详见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。

## 镜像

| 日期 | 文件 | 字节 | SHA-256 | 烧录 |
| --- | --- | --- | --- | --- |
| 11-26 | <code>xiaoban-cardfix-20261126.bin</code> | 3,844,048 | 7c1b5dcc…5bd04ed8 | ota\_0 |
| 11-26 | <code>xiaoban-voice-20261126.bin</code> | 3,843,472 | D1E4A715…76C37650 | ota\_0 |
| 11-24 | <code>xiaoban-drawer-fix.bin</code> | 3,842,016 | — | ota\_0 |

## 补丁

- <code>server/xiaozhi-reading-window-20261126.patch</code>（VAD 断句）
- <code>server/xiaozhi-reading-asr.patch</code>（100ms 门槛、空转写）
- <code>server/xiaozhi-reading-language.patch</code>（中文语种提示）
- <code>server/xiaozhi-tts-local-drain.patch</code>（TTS 本地排空）

## 备份

- <code>/root/reading-window-20261126/</code>（VAD 三文件）
- <code>/root/xiaoban-voice-20261126.ITOsdD2A/</code>（语音联调快照）
- <code>E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin</code>

## 验收记录

- 11-24 实机：COM9 烧录、触屏抽屉、字卡 shown（<code>handoff/logs/20261124-board.log</code>）
- 11-26 固件：串口 <code>stale card ignored</code>，无 <code>card shown</code>（<code>work/live/test_run.log</code>）
- 回归：7 项通过；语文自答 115/115；VAD 仿真 5/5

## 历史实物验收顺序

1. 先记录固件版本、当前串口和测试场景，上电观察模型加载及 idle。分别说“小伴”“小伴小伴”“你好小伴”，逐次记录是否出现 MultiNet hit 和听到问候；另播 30 分钟背景音，记命中数和实际监听时长。
2. 顶部向下滑，按顺序看串口的首个有效帧、触摸坐标、drawer opened；再测字卡显示期间能否打开和关闭抽屉。配网和关机改变设备状态，安排在手势确认之后。
3. 家长选课一次，等设备确认，回答“对”，核对实际题干、字卡、提示和收尾；再开机应保持待机，重新选课后应能再确认。用“开始复习”和普通问候分别验证两个入口。

## 查证线索

- <code>handoff/HANDOFF_小伴_20261123.md</code>（业务基线）、<code>HANDOFF_小伴_20261122.md</code>（板型与早期故障）、<code>handoff/logs/serial-verification.md</code>（原始唤醒实验）。
- CST816S 在触摸事件后的短时间内应答；上电时一次无应答不足以定位接线故障。

## 11 月 28 日本机与圆屏验收

- 当日 COM8 测试镜像 <code>firmware/xiaozhi_tutor/xiaoban-round-ui-localdev-20261128.bin</code>，5,308,832 字节，SHA-256 <code>07a10a8c04c1430ce5f94ff64b853ce92afd2290c2a095b5600ad580394c5fa8</code>，只刷 <code>ota_0</code>，写后校验通过。
- 刷前当前槽的完整读回 <code>E:/挑战杯-圆屏界面备份-2026-11-28/ota_0-before.bin</code>，SHA-256 <code>c91b95def23186afd8930d95a0c4bd6c03319a626d37fe021eb6bdaa1c37f1d6</code>。源码备份在 <code>handoff/2026-11-28-round-ui/</code>。
- 换行复验见 <code>work/round_ui_serial_wrap_20261128.log</code>，选择题 2 行、长文本 5 行。四页长选项和其他界面模式见 <code>work/round_ui_serial_final_20261128.log</code>。本机迁移证据见 <code>handoff/小伴本机开发环境-20261128.md</code> 和 <code>E:\xiaoban-dev\logs\evidence\</code>。
- 完整变更见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。
</content>
</page>
