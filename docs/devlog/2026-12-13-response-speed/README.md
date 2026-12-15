# 本机回复提速
2026-12-13 本机 8092、8096、小智已更新。语音缓存 79 条，按真实队列预合成，动态回复流式传输，正确时口播简短反馈。150 tests OK。运行目录脚本 check.py 模拟传输，真实 Opus，首包 2.27–3.80ms，不含识别、网络、硬件。六端口与四接口验证见 verify.log。收音模拟见 asr/，普通聊天见 chat/。未刷机、未部署公网、待真人确认。
回退用 runtime/ 同名文件恢复。base.py 与 completeness.py 对应 core/providers/asr，cosyvoice3_local.py 对应 core/providers/tts，tutorFlow.py、knowledgeVoice.py、reviewAudio.py 对应 core/handle，其他对应 workspace/server。新增 reviewSpeed.py 与 fast_audio/ 在旧版不读取。按 run_service.py 重启 8000、8096、8092。
