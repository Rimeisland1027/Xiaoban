## 2026-12-13 复习邀请与聊天边界
- 11:33:40 询问《古诗三首》第 16 题是否续练。11:33:53 转写“从头开始。”准确，但旧版清掉邀请后转入聊天，随后讲了小刺猬的故事。
- 新版在整课邀请或整课练习中先确认重开。45 秒内说“确认重来”才从课时第一题开始，历史成绩保留。“取消”保留原进度，“继续复习”接着练。选课、学生或进度改变时拒绝旧确认。邀请期间含糊回应先追问，明确要求讲故事可转聊天。无复习上下文时“从头开始”不重置课程。今日复习、错题练习不支持整课重开。
- 临时学生模拟第 16 题取消、重开、过期、换课和历史记录保留。132 项本地回归通过。已同步本机服务，未刷机、未部署公网、未重置真实进度。真机外放及儿童口语待验证。交接见 docs/devlog/2026-12-13-review-boundary/。

tests.log 为全套回归，verify.log 为四份文件、六端口及四个接口校验。回退时停语音和 8096，将 runtime 中 course_plan.py、knowledge_identity.py 还原至 E:/xiaoban-dev/workspace/server，knowledgeVoice.py、tutorFlow.py 还原至 E:/xiaoban-dev/src/xiaozhi-server/core/handle。用 scripts/start-all.sh 重启。工作区原件在 before，新增测试 server/test_review_boundary.py。
