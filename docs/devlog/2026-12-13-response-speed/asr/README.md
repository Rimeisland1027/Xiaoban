# 收音和转写重叠

## 证据
- 依据本机最后一次《古诗三首》复习的 12 条转写，保留平时真实 ASR 耗时，按 32 毫秒 VAD 帧向上取整。等待静音到提交的均值估算 2947 → 1107 毫秒；开放题 5 题 4179 → 1261 毫秒，读音题 2 题 1312 → 704 毫秒，背诵 5 轮 2368 → 1114 毫秒。模型耗时、网络、扬声器时间均不在这个估算内。开放口答仍靠句式判断是否说完。真实儿童迟疑、改口和转写质量需要真机复测。
- timing.log 来自 simulate.py，使用已有转写和耗时做离线推算。脚本不会导出真实转写内容。replay.log 来自 replay.py，使用本机 Silero、本机未标注的短音构造多段语音，以及脚本提供的分段转写。将样本末尾约 608 毫秒的全零静音去掉，只保留两个空帧，避免加上样本内静音再加 2.5 秒测试间隔后误超 3.3 秒上限。排序题停 2、3、4 秒，开放题因果未说完停 1.8、3、4 秒，背诗半句停 1、1.8、2.5 秒，均能合并。未跑真人音频识别。
- tests.log 是 server/test_fast_turns.py 的 8 项测试。test_policy.log 是原策略的 1385 题覆盖检查。语言模型未参与端点识别。
## 部署位置
- voice/asr_base.py → E:/xiaoban-dev/src/xiaozhi-server/core/providers/asr/base.py
- voice/completeness.py → E:/xiaoban-dev/src/xiaozhi-server/core/providers/asr/completeness.py
- server/listen_policy.py 与 server/poem_coach.py → E:/xiaoban-dev/workspace/server/
- 复习时在静音窗口内提前试转写，识别完成后只等剩余保护时间。新语音到来会作废在途识别。转写前仅裁当前 VAD 已判定为静音的帧，保留至少 240 毫秒尾部及原始上报音频。短词和算术中途停顿时，重新整段识别，减少分词和拼接错误。开口等待、最长回答和未完成续说上限保留。后台聊天使用的无题型 ASR 路径未改时序。
## 回退
before/ 存放改动前原文件。base.py 来自本机运行目录，其余三份备份与 E 盘运行副本起始哈希一致。回退时将上述位置的同名文件还原并重启本机服务。asr_base.py 是本次引入的工作区副本。
