
## 知识树新版已同步到本机

据当天本地交接，工作区的横向知识树已同步到 <code>E:/xiaoban-dev/workspace</code>，8096 已重启。8088 读取本机图谱时看到了六下 226 个知识点和 127 条关系。关系由 <code>outline</code> 下发，未执行关系入库。截图和回退说明见 <code>handoff/2026-12-11-knowledge-tree-structure/README.md</code>。

## 下周演示评估

<b>现有功能足够做一次短演示，真机能否稳定演完仍待验证。</b> 下一步计划和验收清单在 <mention url="https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c">01 · 当前状态与交接</mention>。

### 现场最容易出问题的地方

- <b>局域网地址已变。</b> 检查时电脑 WLAN 是 <code>192.168.11.237</code>。昨日编译的固件、语音服务和字卡地址仍指向 <code>192.168.120.237</code>。当时六个服务端口均未监听，未检测到串口。昨日镜像尚未刷写。下次先核对演示网络，两个地址都不能直接当作现场地址。
- <b>六下整课没有把结果写回知识树。</b> 家长选课后，六下整课走 8092。模拟答对 <code>YW6X-L01-R1</code> 后，答题日志记为 <code>good</code>，已进下一题，个人知识点的练习次数和分数均未变。
- <b>单题存在漏记。</b> 语音端只转交 <code>good</code> 和 <code>weak</code>。隔离复测中，六下单题独立答对能更新知识树，答错（<code>wrong</code>）和追问后补对（<code>assisted</code>）均未更新。代码中 <code>partial</code> 也未被转交。知识服务收到转写后还会再判一次。
- <b>语义判分依赖外网。</b> 六下多数口答题请求外部模型，超时设置为 8 秒。提前准备题音只能减少合成等待。弱网时优先演示不调用外部语义判分的认读题，保留局域网和本机服务。

### 彩排题和预期结果

1. <b>语文主线。</b> 打开[单题练习](http://127.0.0.1:8088/xiaoban/debug.html)和[知识树](http://127.0.0.1:8088/xiaoban/knowledge-tree.html)，先定位《北京的春节》生字认读。依次选 <code>YW6X-L01-R1</code>「眨眼、元宵」和 <code>YW6X-L01-R2</code>「小贩、恰好」。两题都对应 <code>yw6x.k001</code>。样例库内存副本中，两次独立答对使掌握度从 32 到 46 再到 57，练习次数从 1 到 3，等级从薄弱变为巩固中。现场按实际起点展示变化。
2. <b>数学备选。</b> <code>MA6X-01-Q01</code> 要求回答月球夜间气温并带单位。先答「负一百八十三」，等小伴追问，再补「摄氏度」。此前文本接口验证为辅助完成。外网和真机未通过彩排前，保留为备选。

当前档案的 226 个知识点已有预填的样例掌握数据，检查时个人答题明细只有 3 条。演示要说明样例来源，展示本次练习带来的变化。现场读真实记录时不带 <code>?demo=1</code>，该模式会暂停真实刷新。

### 测试和交接

- 本机使用 <code>E:/xiaoban-dev/venvs/banxue/Scripts/python.exe</code> 运行服务端回归，82 项通过 81 项。剩余的 <code>test_voice_auth</code> 用例缺少 <code>_speak_review_start</code> 模拟方法，在内存补齐后单独复测通过。测试文件未改。
- 本次对照使用 E 盘运行代码、临时答题库和知识库内存副本，模拟了设备、音频和网络传输。未改原学习库、代码或配置，未部署公网、未刷机，真机口答和跨设备联网待验。
- 排查入口为 <code>firmware/xiaozhi_tutor/server/tutorFlow.py</code>、<code>server/xiaoban_service.py</code>、<code>server/knowledge_identity.py</code> 和 <code>web/xiaoban/knowledge-tree.js</code>。本地交接见 <code>handoff/小伴日志-20261212.md</code>。

