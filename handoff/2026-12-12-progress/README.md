## 网页选课＋旧题热身＋复习断点续练 · 12 月 12 日

- 网页选课与记忆曲线合并。说「开始复习」：先热身到期旧题（每个到期知识点一道，优先原错题，最多 5 道），再练网页所选课时。新课中答错或部分答对的题追加到本轮末尾再练一次。「只学新课」跳过热身，「复习错题」只练历史错题（最多 5 道），「今天复习什么」预览安排。结束时汇总独立答对、提示完成、需再练、未计分。
- 进度实时保存：每答一题写库。「结束复习／退出复习／暂停复习」或断连、重启后，再说「开始复习」从中断题继续，连同上次追问。按学生、设备、课时各存一份，切到别的课再切回也能续。整课完成后当天（电脑本地日期）再说开始复习，回答「今日复习已经完成啦！」，跨日可重新开始，换一课不受影响。「结束上次复习」仍放弃旧会话。
- 唤醒邀请优先网页所选课：有断点说「《课名》练到第N题了，要接着练吗？」，否则说「先复习N道旧题，再练《课名》」。没选课时回退原今日复习邀请。
- 旧 8092 选课里尚未开始新会话的进度会被接续（六下第 5 课停在第 4 题 YW6X-L05-C2，含追问）。8096 原漏加载网页的 48 个课时，已补齐，177 个课时全部有题。

### 验证（本地通过 ≠ 真机通过）
- 服务端 105 项回归通过（tests.log）。注意须用 `E:/xiaoban-dev/venvs/banxue/Scripts/python.exe`，系统 Python 3.10 缺 `enterContext` 会报 21 项错误。
- check.py：真实库副本重启服务三次，第 1 次恢复到第 4 题并保留追问，推进后两次重启都回到第 5 题（check.log）。
- wake.py：本机语音服务真实播出断点邀请，回答「等会儿」后会话不变（wake.log）。该测试触发了内存中的半小时邀请间隔，20:42 触发，21:12 自然过期，无需重启。
- 工作区与 E:/xiaoban-dev 运行副本哈希一致；8000/8003/8088/8092/8096 在监听。
- 未刷机（固件未改），未部署公网。真机待验：退出／断电重启后续练、当天完成提示、热身转新课播报、圆屏「复习 N/M」进度。

### 改动与回退
- 新增 `server/course_plan.py`、`server/test_course_progress.py`；改 `server/knowledge_identity.py`（/device/course、/device/pause，补齐课时）、`server/knowledge_review.py`（课程会话判分、追问恢复、错题追加、汇总去重）、`firmware/xiaozhi_tutor/server/knowledgeVoice.py`（口令、暂停代替取消、邀请）、`tutorFlow.py`（去掉六下绕行分支）。
- 数据库新增表 `kg_bookmark`（CREATE IF NOT EXISTS，只加不改），真实库已有。回退可保留该表。
- 回退：before/ 下同名源码恢复到工作区 server、firmware/xiaozhi_tutor/server，删除 course_plan.py；同步 E:/xiaoban-dev/workspace/server 与 src/xiaozhi-server/core/handle，重启 8096、8092 和语音。before/ 含改动前的 knowledge.db 与 xiaoban-dev.db 副本（含学习记录，仅本机保管）。
