## 复习圆屏残留和单字认读
- 17:40:29 聊天转写出现 No.，17:40:50 开始复习。圆角框是上一轮聊天字幕。复习提示播报前先清空字幕，保留普通聊天和选择题功能。8092 原来从旧库取字卡，返回旧网段地址。现改为按设备绑定读 8096 的活动字卡，恢复同一题时刷新版本号，旧网段的残留卡不再下发。
- 认读中曾收到多次确认词、旁白和纯标点。空白不追问，单字题忽略明显长句和多余确认，听不清同一题最多提醒一次，仍可继续回答。支持带引导语、同字重复、同音同调，保留错调判定。多字重试不再念出答案。
- 本机此前认读静音实际为 1000 毫秒。仅单字题放宽短音门槛，停顿改为 600 毫秒；多字和英语未改。模拟语音检测帧时，连续三个阳性帧（96 毫秒）可送识别，一两个不会触发。此测试不代表实际识别率。
- 本机 88 项回归通过，六端口正常。带设备标识请求读到当前 WLAN 上的字卡，下载 16200 字节。真机轮询正常。修复前的三上整课已写入个人星图，核对时共 6 个知识点、7 次作答。第一题先记错再答对，旧记录未改。修复后屏幕观感和真人短音待验，未刷机、未部署公网。备份见 `handoff/2026-12-12-review-display/`。
## 回退与证据
- 以此目录同名备份恢复 server/xiaoban_service.py、server/knowledge_review.py 和 firmware/xiaozhi_tutor/server/tutorFlow.py，前两份同步到 E:/xiaoban-dev/workspace/server，第三份同步到 E:/xiaoban-dev/src/xiaozhi-server/core/handle。silero.py 备份恢复到该 core/providers/vad 目录。重启本地 8092、8096 和语音服务。测试原件 test_knowledge_review.py，新建 test_review_display.py 和 server/xiaozhi-single-reading.patch。
- reading-tests.log 为回归，check_vad.py 和 vad.log 为模拟检测帧，display.json、stats.json 为读接口结果。未改历史答题和配置。
