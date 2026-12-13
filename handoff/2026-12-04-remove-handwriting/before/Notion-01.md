Here is the result of "fetch" for the Page with URL https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c as of 2026-12-04T02:28:50.629Z:
<page url="https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c">
<ancestor-path>
<parent-database url="https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff" title="挑战杯 · 小伴伴学机器人｜知识库首页"/>
</ancestor-path>
<properties>
{"title":"01 · 当前状态与交接"}
</properties>
<iconMetadata>null</iconMetadata>
<content>
## 截至 2026-12-04

- 本机新增独立手写练习，载入 41 道书写题。合成笔迹经 DeepSeek 返回「山水」，现有 632 道语音单题仍可读取，伴学回归 9 项通过。
- 圆屏配网与手写页面代码已同步至 E 盘构建工程，已修复两处 LVGL 标志类型错误并通过固件编译（<code>xiaozhi.bin</code> 5,337,920 B），服务端回归 71 项通过。新固件已刷入 <code>COM9</code> <code>ota_0</code> 并通过串口启动验证（<code>STATE: idle</code>、无 panic、UI 与触摸就绪），本机服务当前未启动（OTA 请求超时），触屏配网与手写页实测及公网部署尚未完成。见 <mention url="https://app.notion.com/p/42b2eafc9ddc81358515fab63292d33e">小伴开发日志｜2026-12-04</mention>。

## 截至 2026-12-03

- <b>语文全册题库</b>：当前语音题库 407 题，按八个单元接入本地运行题库与调试页；160 条唯一播报文案均有有效 WAV。41 条书写任务已移出当前语音题库并备份，等待屏幕书写功能。
- <b>儿童口语审校</b>：全册逐题复审，修改 142 题；播报最多两个小问，长材料和比较信息放到屏幕。背诵均以“请你背诵……”开头；除指定保留的 <code>YW3S-V2-C023</code> 外，比较题均重写并重新生成语音。
- <b>CosyVoice3 伪音修复</b>：改用同一音色干净参考音、匹配短提示词和 120 ms 数字静音前导。406 题使用新方案，C023 按要求保留旧语音；缺失、文案哈希不匹配、损坏 WAV 和前导静音异常均为 0。
- <b>本地验证</b>：8092、8000/8003 与 8095 已重启并加载本地数据，缓存命中映射已核对，回归 71 项通过。公网未部署，真机整课和人工试听仍未完成。
- <b>规范入口</b>：<mention url="https://app.notion.com/p/42b2eafc9ddc811ab278dfbb3f830a54">05 · 语音生成规范</mention>、<mention url="https://app.notion.com/p/42b2eafc9ddc81a4bbaec2d1481433b9">06 · 题目设计规范</mention>。当天改动详见 <mention url="https://app.notion.com/p/42b2eafc9ddc8190897eef2f5a28ed31">小伴开发日志｜2026-12-03</mention>。
- <b>单题练习与显示修复</b>。本机及同一局域网均可打开单题练习，当前可加载 632 道题。复核全册新增题后，17 道题的网页和圆屏文案已去重。实物圆屏与另一台局域网设备仍待复测。知识图谱已确认两道真机数学单题入库，目前已记录 65 道题的知识点映射。

## 截至 2026-12-02

- <b>知识图谱 T05 设备鉴权</b>：语音桥接改成「操作员发放的设备持有证明」（<code>X-Xiaoban-Proof</code>，±300 秒、单次使用、按绑定条目撤销、proof ≥16 字节）；桌面与 <code>E:/xiaoban-dev/workspace</code> 各 60 项测试通过。仍未解除阻塞：明文 <code>ws://</code> 的重放面、auth 模式未定稿、设备 NVS 还没有 <code>kg_proof</code>。
- <b>固件</b>：原 <code>C:\xz\xiaozhi</code> 源码目录丢失，已按归档 base（xiaozhi-esp32 1.4.5）+ 工作区源码在 <code>E:\xiaoban-dev\firmware\xiaozhi</code> 重建并编译（app 5,315,296 B，sha256 <code>05b7b557…</code>），已刷真机 <code>ota_0</code>；MultiNet 唤醒词由汉字改拼音后可用。
- <b>本地网页</b>：新增只读知识图谱页 <code>server/knowledge_web.py</code>（127.0.0.1:8099，SQLite 只读），当前未常驻。
- <b>未完成</b>：复习程序 bug、设备与 PC 同网段（设备曾切到 192.168.14.x）、NVS proof 正式化、<code>XIAOBAN_KG_BINDINGS</code> 固化进启动脚本。
- <b>历史记录（12-03 13:16）</b>：8000/8003/8088/8092/8096 与页面实例当时全部停止；后续本地服务已在当天重启并加载语文全册数据。
- 详情见 <mention url="https://app.notion.com/p/42b2eafc9ddc817ea599f9e9298ac9bf">小伴开发日志｜2026-12-02</mention>。

## 截至 2026-11-29

- <b>本地完整后端</b>运行于 <code>E:\xiaoban-dev</code>。四项服务分别为 8088 网页网关、8092 伴学 API、8095 CosyVoice3 和小智语音（8000/8003）。双击桌面的 <code>启动小伴.cmd</code> 打开菜单，输入 <code>0</code> 开启后端、<code>1</code> 关闭后端、<code>2</code> 查看实时监视。
- <b>本地语音</b>默认使用 <code>CosyVoice3Local</code>。普通聊天动态合成，正式复习和单题调试优先使用题目缓存，未命中时动态合成。225 题对应 217 个音频文件，已查齐，逐题试听待确认。
- <b>验收</b>：本地页面、反代、OTA HTTP、模拟设备 WebSocket 握手、CosyVoice3 动态合成和四路实时日志通过。真机完整课时以及真人口答、触控点选和屏幕观感待验。详见 <mention url="https://app.notion.com/p/4272eafc9ddc81f48869eb68e909fab0">小伴开发日志｜2026-11-29</mention>。

## 截至 2026-11-28

- <b>当前真机</b>使用 COM8 的 <code>ota_0</code>，镜像 <code>xiaoban-round-ui-localdev-20261128.bin</code>（SHA-256 <code>73cba79e…9dba0f</code>），连本机开发环境。
- <b>当前本机</b>为 <code>E:\xiaoban-dev\</code>，主链路服务为 8088、8092、8000/8003。语音恢复 EdgeTTS（晓晓）和 FunASR／SenseVoiceSmall。8090/8095 留作可手动启动的兼容服务。
- <b>已验收</b>网页下发后的认读、普通文本、选择题和长文本布局。最新固件加入中文标点禁则和英文整词换行，隐藏圆屏 Wi-Fi 图标，单字认读从字体轮廓生成原尺寸 4 位灰阶字形，真机「坝」字确认启用。真机记录为选择题题干 2 行、长文本 5 行，单题调试均在朗读结束后开启答题收音。
- <b>待补测</b>真人口答正确判分、最终版触控点选判分、表情、翻页与认读抗锯齿的实物屏幕观感。公网版本继续保留。实测与回滚见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。

## 截至 2026-11-26 23:20

- <b>固件</b>：COM8 的 <code>ota_0</code> = <code>xiaoban-cardfix-20261126.bin</code>（3,844,048 B，SHA-256 7c1b5dcc…5bd04ed8）。串口确认：<code>STATE: idle</code> 后出现 <code>stale card ignored</code>，无 <code>card shown</code>。
- <b>小智服务</b>：已部署今日版本（ASR 首个回答 100ms 门槛、读词断句 1000ms、最短语音 120ms、空转写交回复习、TTS 本地排空）。备份 <code>/root/reading-window-20261126/</code>、<code>/root/xiaoban-voice-20261126.ITOsdD2A/</code>。
- <b>8092</b>：已部署同音容错判分、选择题 <code>display_text</code>、跳题调试入口 <code>POST /api/set_start</code>。
- <b>11 月 27 日人工验证</b>：用户已人工验证语文第一课，反馈没有大问题。
- <b>待验证</b>：选择题纯文字长题干和长选项的换行、三个唤醒词命中率与 30 分钟误唤醒率。
- <b>11 月 27 日休眠功能</b>：整句休眠口令和空闲 15 秒固定结束语已部署小智语音服务，WebSocket 测试验证主动断开与超时播报后断开。真机待验收，线上回滚备份在 <code>/root/2026-11-27-voice-sleep/</code>。见 <mention url="https://app.notion.com/p/4252eafc9ddc81fda846d823123a8503">小伴开发日志｜2026-11-27</mention>。
- <b>回滚</b>：固件原槽备份 <code>E:\挑战杯-语音升级备份-2026-11-26\ota_0-更新前完整读回.bin</code>；服务端按上述备份目录恢复后重启。
- <b>11 月 27 日复习题调试页</b>：225 道题可在网页按 <code>qid</code> 或题干搜索并一键下发，跳过正式选课确认。浏览器、模拟语音链路、本地回归及固件编译均通过。网站和两项后端已部署，COM8 已刷调试固件。公网网页直达、认读字卡、长选择题播报及回到聆听均经真机串口验证。见 <mention url="https://app.notion.com/p/4252eafc9ddc81fda846d823123a8503">小伴开发日志｜2026-11-27</mention>。

## 接手三步

1. 读「00 · 开工必读」。
2. 读本页，确认固件与服务端的真实版本。
3. 拉「02 · 开发日志」里最新一篇，再动手。

## 维护对象

| 维护对象 | 入口 | 核对什么 |
| --- | --- | --- |
| 家长选课 | <code>web/xiaoban/index.html</code>、<code>server/xiaoban_service.py</code> | <code>/api/select</code> 保存后用 <code>/api/selection</code> 核对课时 |
| 确认与出题 | <code>server/tutorFlow.py</code>、<code>server/xiaoban_service.py</code> | 说“开始复习”进入；确认与判分由题库服务执行 |
| 题库 | <code>knowledge_base/*.json</code> | 语文全册附加题库 407 题；原有试点题库仍保留 |
| 字卡 | <code>server/pinyin_map.json</code>、<code>tutor_feed.cc</code>、<code>xiaoban_display.cc</code> | 认读题出 1bit 卡；选择题走纯文字 |
| 唤醒 | <code>firmware/xiaozhi_wake_xiaoban/</code>、<code>tools/srmodels_dump.py</code> | MultiNet “小伴”，保留“你好小智” |
| 触摸 | <code>cst816_touch.cc</code>、<code>xiaoban_display.cc</code> | I²C 0x15，SDA GPIO1 / SCL GPIO2 |

## 历史基线

- <code>handoff/HANDOFF_小伴_20261123.md</code>（业务基线）、<code>HANDOFF_小伴_20261122.md</code>（板型与唤醒）
- 日志：「小伴开发日志｜截至 2026-11-24」、11-25、11-26 三篇在「02 · 开发日志」下
</content>
</page>
