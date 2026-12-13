## 读音题提示与判分 · 12 月 13 日
- 已接续 12 月 12 日夜间交接。本机 287 道读音题使用 280 条去重提示。答错只念“正确的读音是……”和答案。同一词考两个字的 9 条只读一次，也接受孩子完整读一遍。多词题收音不足时多等约 1.5 秒，考查字仍核对读音，非考查字放宽声调要求。断点续练与单题调试都使用新提示。
- 原版整词标注的音节转写比对通过 239/280。补齐普通文本对照 146 条，普通版通过 239/280。已试听原版 41 条异常及新版答案片段，针对“脉脉”“奄奄待毙”“弓缴”等词修正，预生成固定音频。最终 SenseVoice 音节比对 248/280，32 条未自动匹配，包含单字转写为英文字母和同音误识。转写不判声调，听感复核也不能替代真人验证。
- 已同步本机 8092、8096 和语音端，117 项回归通过。运行副本逐题核对 287 道的缓存、字幕和断句策略，六端口正常。未刷机、未部署公网，未用真人答题。还需验证设备外放、词间停顿、儿童读音误识；真实语音的声学判分阈值尚未校准。
- 交接、逐条清单、试听和回退见 handoff/2026-12-13-reading/。

运行文件为 server/xiaoban_service.py、listen_policy.py、knowledge_review.py 和 firmware/xiaozhi_tutor/server/tutorFlow.py、reading_hints/。新增 server/test_reading_hints.py。原始代码分别在 before/（工作区）与 runtime/（E 盘同步前）。回退时恢复各自同名文件至工作区、E:/xiaoban-dev/workspace/server 和 E:/xiaoban-dev/src/xiaozhi-server/core/handle，停用新增测试并重启知识、伴学、语音服务。旧版不读取缓存。不涉及学习数据库改动。
生成使用 generate.py 补普通文字、build.py 构造提示、variants.py 和 again.py 试听备选、pack.py 固化选中音频。缓存按完整提示标记文本 SHA256 命名。三个单字缤、凝、夺在试听后保留旧版更清楚的录音。胳臂按题库 gē bei 采用胳呗的合成近音，显示仍是胳臂，轻声请重点复核。新题无缓存时动态合成。不要把 248 当成学生判对数。班课多词未说完时保留原题，识别把眨听成茶等情况仍可能被误判。
check 见 tests.log、verify.log、start.log。verify.py 使用 E 盘实际模块并模拟传输，检查缓存哈希、字幕、半句和完整句策略及本机 HTTP，不等同端到端真机。运行副本验证脚本的 banxue 环境提示可选 funasr_onnx 不可用，音频对照实际用 banxue8090 环境的 sherpa_onnx。verified.json 的 text 为合成默认文案，实际选用音频以 sha256 和 pack.py 为准。试听.wav 选取八条缓存，供离线回放。
