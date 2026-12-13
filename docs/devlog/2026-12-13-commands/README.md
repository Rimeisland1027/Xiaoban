## 2026-12-13 复习语音指令
- “下一题”“这题先跳过”“这题我已经会了”都不计分，不增加掌握度。“这题待会儿再做”移动到队尾，整课和今日复习保留提示与带背进度，最后一题保留原位，可继续、暂停或跳过。单题调试无队列。旧版 8092 直接答题延后时从题首重练。
- “这题我不会”进入提示或带背，提示后答对记辅助。1385 题文字模拟中 1382 题进入引导，3 道缺原文时提示对照课本并跳过。普通题使用现有提示和学科话术。
- 128 项回归通过，运行目录 7 个文件一致，本机服务已重启，六端口、四接口正常。未刷机、未部署公网。待真机验证儿童口语转写、收音与播报。交接见 docs/devlog/2026-12-13-commands/。

回退时停止本机 8092、8096 和语音服务，runtime 中 completeness.py 还原至 E:/xiaoban-dev/src/xiaozhi-server/core/providers/asr，knowledgeVoice.py 和 tutorFlow.py 还原至 core/handle，其余还原至 E:/xiaoban-dev/workspace/server。使用 scripts/start-all.sh 重启。工作区原件见 before。新增 review_commands.py 与 test_review_commands.py，无表结构修改。测试证据见 tests.log、bank.log、verify.log。
