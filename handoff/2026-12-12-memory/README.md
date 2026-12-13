## 今日复习 · FSRS 第一版
- 本机已更新 8096、语音服务和知识星图。对小伴说「今天我要复习什么」预览，「开始今日复习」出题，「结束复习」退出。原来的「开始复习」保留。按设备绑定的学生排课，多名学生且没有选中档案时不猜人。星图的「今日复习」显示计划和最近五轮报告，琥珀圈表示到期，详情显示估计回忆率。
- 用 py-fsrs 6.3.0、目标保留率 90%，每个学生每个知识点一张卡。只重放已映射的正式记录，排除样例。独立答对用 Good，答错或部分答对用 Again 并约 10 分钟后复习，辅助完成用 Hard 并约一天后复习。按到期时间排序，每轮最多 5 题，优先未练或最久未练的同点题。没到期不强行填题。跳过和未判分不推进记忆。尚未用儿童数据校准。
- 95 项服务端回归通过。Chrome 读取 10 个可安排点，其中 4 个到期。真实学习库只读复制到内存，模拟 4 题全部独立答对，映射及报告正确，模拟到期数变为 0。真实记录未改。语音口令用模拟连接验证。六端口及本机 OTA 正常。电脑 WLAN 已为 172.20.10.3，原设备和 OTA 地址仍为 192.168.11.237。未切网、未刷机、未部署公网。真机语音全程待验。交接见 handoff/2026-12-12-memory/。

入口 server/memory_plan.py，server/fsrs_vendor/ 保留包及许可证，server/test_memory_plan.py，server/knowledge_identity.py，server/knowledge_review.py，firmware/xiaozhi_tutor/server/knowledgeVoice.py，web/xiaoban/knowledge.html 和 knowledge.js。未改表结构。身份验证、设备绑定和已开始会话沿用 8096。回退前结束已开始的今日复习，恢复 before 下五份同名源码到工作区及 E:/xiaoban-dev/workspace 对应服务与网页，knowledgeVoice.py 的运行目标为 E:/xiaoban-dev/src/xiaozhi-server/core/handle/。重启知识和语音服务。新增模块不再引用即可。final.log 是回归，local.log 是回环检查，smoke.log 对应该次在内存模拟的四题，dom.html 为本机浏览器结果，仅本地保管。旧网络探测失败见 check2.log。
