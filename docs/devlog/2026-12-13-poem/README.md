## 2026-12-13 古诗带背
- 回放日志里的“我不会”“我也不会被”“我也不会背”转写，改为提前结束收音等待并进入逐句跟读、半句提示连背、隐藏正文整首背诵。可说“提示一下”“我自己背”“下一题”。连续卡住先收尾，取消同一节课末尾重复整首。
- 29 道背诵题中 26 道有正文，另 3 道引导对照教材。三年级保留家长核对。跟读过程不判分，整首在帮助后完成记辅助，独立完整背出才记正确。整课支持暂停续练。
- 《寒食》《迢迢牵牛星》《十五夜望月》22 条缓存已试听，修正“脉脉”和“落谁家”。其余按需合成，未逐条试听。122 项本地回归通过，已同步本机服务并验证六端口、四接口和缓存。没有部署公网或刷机。仍需实机检查收音延迟、儿童跟读误识、屏幕和外放。
- 交接及回退见 docs/devlog/2026-12-13-poem/。

## 验证及回退
- tests.log 为 server 全部 unittest，verify.py 与 verify.log 核对运行目录和端口。独立检查进程未安装 funasr_onnx，未对真实录音做识别验证。hanshi-recitation.wav 为示范音拼接。
- 回退先停本机语音、8092、8096。runtime 中 completeness.py 还原到 E:/xiaoban-dev/src/xiaozhi-server/core/providers/asr，tutorFlow.py 和 knowledgeVoice.py 还原到 core/handle，其他还原到 E:/xiaoban-dev/workspace/server。用 scripts/start-all.sh 重启。工作区原文件在 before，新增 poem_coach.py、test_poem_coach.py、completeness.py、poem_audio 可另存移出。无数据库结构变更。
