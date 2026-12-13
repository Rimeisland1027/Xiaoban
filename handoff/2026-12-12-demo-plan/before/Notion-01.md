Here is the result of "fetch" for the Page with URL https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c as of 2026-12-10T08:58:25.866Z:
<page url="https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c">
<ancestor-path>
<parent-database url="https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff" title="挑战杯 · 小伴伴学机器人｜知识库首页"/>
</ancestor-path>
<properties>
{"title":"01 · 当前状态与交接"}
</properties>
<iconMetadata>null</iconMetadata>
<content>
这页只写现在还成立的事。某一天的过程看开发日志。日志前半段和后半段不一致时，以后半段为准；和本页不一致时，以本页为准。

## 现在能用什么（2026-12-07）

本机家长页已经接上六年级下册语文、数学、英语，用的是 v1.3-Codex 定稿。可选 43 个课时、541 道题。定稿里另有 246 个知识点；写进星图目录的是 226 个。两个数字都在当天记录里，少掉的 20 个没有说明是哪些，不要猜。英语有 5 道标成 excluded 的辨音题，留在定稿里，不进这 541 道。

18 道演示题在本机接口上用正答和错答或漏答对过，36 组都过了。古诗逐字答例 138 条过了。三科各有一条实际合成的样音，格式是 24 kHz、单声道、开头 120 毫秒静音。语文那条样音用 SenseVoice 转写时出现同音字，人还没听，真机也没收过音。

六下个人知识星图已经写进正在用的本机库 <code>E:/xiaoban-dev/data/knowledge-dev/knowledge.db</code>。库里一共 337 个知识点，其中六下 226 个；映射 717 条，发布记录 88 条。认读题 <code>YW6X-L01-R1</code> 作答「眨眼 元宵」之后，星图从 2 个知识点变成 3 个，新节点是 <code>yw6x.k001</code>（语文 · 第1课生字认读），练过 1 次，掌握分 60，程度是 consolidating。8096 和 8088 都看到了这个点。证据在 <code>handoff/2026-12-07-g6x-knowledge-star-map/</code>。

知识星图还是家长页里那张星系图，三科和轨道已经拉开，默认停在行星这一层。放大到卫星层后，知识点用细线连回自己的分类；只有点中一个点，才画出它和别的点之间的先修、相关。

2026-12-10 本机知识树已整体重做。层级是学科（一棵树）→ 单元（一根主枝）→ 课时（一簇叶子）→ 知识点（一片叶子）；叶片颜色和花果表示掌握程度。第一次打开从树苗长到现在；之后每次打开只播上次打开以来的新叶、进步和复习；页面开着时每 15 秒读一次记录。点科目、单元、课时、叶子逐级看详情，另有搜索、列表、分类筛选和生长时间轴。六下 226 个知识点均匹配课时，桌面和手机尺寸已用截图验过。真机新作答和实体手机手势待验，公网未部署。

页面：<code>http://127.0.0.1:8088/xiaoban/knowledge.html</code>、<code>http://127.0.0.1:8088/xiaoban/knowledge-tree.html</code>。

## 英语作答要等多久

本机英语复习和单题调试的句中停顿，从 650 毫秒改成了 2 秒。孩子停一下再继续说，计时会重来。用实际的 Silero 模型回放，1.8 秒的句中停顿不会被掐掉，连续静音 2.4 秒仍会结束作答。语文认读、数学、普通聊天和手动收音没改。小智服务重启过，OTA 返回过 HTTP 200。公网没部署。改完之后的真机口答还没复测。补丁在 <code>handoff/2026-12-06-english-answer-window/</code>。

## 六下题库装到哪一步

2026-12-06 后半段已经装进本机家长选课、出题和判分，不是只停在文稿。公网没部署。真机的播报、屏显和口答判分没验收。六下整库没有预先生成的语音，用的时候再合成。Drive 上的旧稿没有被盖掉。

当天前半段只做了编题和归档，当时确实还没装进程序。后半段装上了。不要再引用前半段那句「今天不是把新题库装进小伴」。过程见 <mention url="https://app.notion.com/p/42e2eafc9ddc816b9cc4e59ec5043c9f">小伴开发日志｜2026-12-06</mention>，交接在 <code>handoff/2026-12-06-g6x-integration/README.md</code>。

## 更早接上、后来没有写撤掉的

这些是 12 月 5 日及以前接上的，后面的日志没有写把它们从本机拿掉：

- 三年级上册语文、数学、英语的题库文件还在本机。语文当时进语音题库的是 407 道；数学后来又接了全册 104 道口答题，旧的 45 道还留着；英语全册是 108 道、40 个课时。家长页现在明确能选的是上面的六下。旧题是不是还出现在同一个选课列表里，12 月 6 日之后没有再数过，不要写成「只剩六下」或「三上已经被换掉」。
- 手写、临写、默写不进小伴题库。12 月 4 日做过手写原型，当天就撤了。
- 中英混合参考音已经听过。2026-12-05 把 8095 换成 v2.1，并重建了当时那套 619 题的缓存。本地生成和服务加载过了。线上和真机播报没验。做法见 <mention url="https://app.notion.com/p/42b2eafc9ddc811ab278dfbb3f830a54">05 · 语音生成规范</mention>。
- 命题的产品规则见 <mention url="https://app.notion.com/p/42b2eafc9ddc81a4bbaec2d1481433b9">06 · 题目设计规范</mention>。六下文本题怎么判，另见 <mention url="https://app.notion.com/p/42e2eafc9ddc816d9b31e45abe60ee57">六下题目编制与文本验收规范 v1.3-Codex</mention>。

## 板子

最近核对的真机是 COM9，应用槽 <code>ota_0</code>，起始地址 <code>0x310000</code>。12 月 4 日最后一次写下并在串口里复测过的，是「念题时不要被自己的唤醒词打断」。木偶题 <code>EN3S-R1-02-1</code> 念到「小伴」没有被掐断，念完回到聆听。圆屏颜色好不好看、孩子开口后判得对不对，没有后文写成已经通过。12 月 5 日到 7 日没有再写刷过固件。

本机怎么开、怎么烧，看 <mention url="https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0">03 · 操作手册</mention>。旧镜像和旧步骤看 <mention url="https://app.notion.com/p/42c2eafc9ddc812bb8f8d9f4e440dbb1">历史规范与步骤归档｜已过时，请勿使用</mention>。

## 接手时看这三处

1. <mention url="https://app.notion.com/p/4242eafc9ddc81a1a6afff866eb80568">00 · 开工必读（每个 agent 先读）</mention>
2. 本页
3. 开发日志最新一篇

## 改东西时从哪进

| 要动什么 | 从哪进 | 改完核对什么 |
| --- | --- | --- |
| 家长选课 | <code>web/xiaoban/index.html</code>、<code>server/xiaoban_service.py</code> | <code>/api/select</code> 保存后，用 <code>/api/selection</code> 看课时在不在 |
| 确认和出题 | <code>firmware/xiaozhi_tutor/server/tutorFlow.py</code>、<code>server/xiaoban_service.py</code> | 说「开始复习」能进去。确认和判分在题库服务里做 |
| 题库 | <code>knowledge_base/*.json</code> | 六下运行页是 43 课时、541 题。三上的旧文件还在，别互相覆盖着改 |
| 知识星图和知识树 | <code>web/xiaoban/knowledge.html</code>、<code>knowledge-tree.html</code>，库在 <code>E:/xiaoban-dev/data/knowledge-dev/knowledge.db</code> | 本机 8088 能打开。新作答要能在星图里看到对应节点 |
| 字卡 | <code>server/pinyin_map.json</code>、<code>tutor_feed.cc</code>、<code>xiaoban_display.cc</code> | 认读出 1bit 卡。选择题走纯文字。英语彩色卡是另一套尺寸，见操作手册里的排查页 |
| 唤醒 | <code>firmware/xiaozhi_wake_xiaoban/</code>、<code>tools/srmodels_dump.py</code> | MultiNet 用「小伴」，同时留着「你好小智」 |
| 触摸 | <code>cst816_touch.cc</code>、<code>xiaoban_display.cc</code> | I²C 地址 0x15，SDA 是 GPIO1，SCL 是 GPIO2 |

## 还没做完的

- 公网没有这几轮的六下题库、星图、知识树和英语 2 秒收音。
- 真机还没看：六下口答和屏显、星图间距、知识树、英语停顿改完后的口答、木偶题的颜色和开口识别。
- 浏览器模拟新增知识点、程度提高、复习三类事件已验证。还需真机新作答后观察个人知识树更新。实体手机上的双指缩放和拖动没有验。
- 六下没有整库预存语音。语文样音的同音字还等人听。

## 更早的基线

业务基线在 <code>handoff/HANDOFF_小伴_20261123.md</code>，板型和唤醒在 <code>HANDOFF_小伴_20261122.md</code>。11 月 24 日到 26 日的日志在「02 · 开发日志」下面。
</content>
</page>
