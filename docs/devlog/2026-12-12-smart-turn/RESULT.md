## 智能断句本机实现与真机验证
- 三科 1385 题覆盖 10 类策略，89 项服务端回归通过。单字 0.6 秒，多字和选择判断 1 秒，数学 1.2 秒，朗读 1.5 秒，英语口答 3 秒，开放题 3.5 秒，排序、背诵、复述 4.5 秒。按题型区分开口等待和最长回答。结构化长答可在停顿 1.5 秒后探测，完整时再等 1 秒。续说、缺要点等情况延长等待，口令可提交。仅作断句，未改评分规则。
- 已同步本机并重启 8092、8096、语音，六端口自检通过。COM8 核验原镜像后仅刷 ota_0，重启联网正常。YW6X-L05-C1 从六行首页翻到五行第二页，首次静音 20 秒触发一次温和提醒，之后保留第二页并恢复聆听。未部署公网。
- 本地 Silero 回放同一来源未标注的短音四次，中间停 2、3、2 秒。模拟四事件转写时合并完整，末段静音 2528 毫秒结束。真实 SenseVoice 回放保留四段但短音转写不一致，未达到四个不同要点，8512 毫秒才结束。不能据此推断真人识别率。下一步请真人说四个事件，测试改口、连续背诵、英文句间停顿和判题动画。日志在本机语音目录 tmp/smart-turn.jsonl，含转写，注意仅在本机保管。证据和回退见 docs/devlog/2026-12-12-smart-turn/。

compare.log 是固定两段短音、插入 0 至 4 秒停顿、已知第二段结束时间的时序模拟。旧版提前结束 5/5，新版 0/5。新版完整样本在音频文件尾后平均 1779 毫秒结束，旧版无完整样本。不能当作用户场景准确率。cases.py 为模拟帧和规则，replay.py 为模型回放，final.log 为结果，real.log 为实机。首次静音提醒同题一次，之后静默等待。主动提交依赖停顿后的识别。规则按标点和字数估计，未做语义判分。
回退先核对设备和应用槽，用 before/xiaozhi.bin 仅恢复当前应用。恢复 before 下同名板级源码，application.cc 对应构建 main，其余对应 main/boards/xiaoban-lcd。before/xiaoban_service.py 恢复工作区与 E 盘 workspace/server。before/workspace.py 和 workspace-knowledgeVoice.py 分别恢复工作区 tutorFlow.py、knowledgeVoice.py。语音运行目录 core 下 connection.py、handle 下 tutorFlow.py 和 knowledgeVoice.py、providers/asr 下 base.py 和 completeness.py、providers/vad 下 silero.py 用 before 同名文件恢复，重启三个本机服务。未改配置。
