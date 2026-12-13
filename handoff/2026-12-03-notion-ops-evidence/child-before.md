当小伴不应答、能显示题目但无声、重复误进复习或显示旧字卡时，用以下步骤找出故障发生在哪一段。准备当前固件源码、语音服务和 8092 服务日志；有实机时以 115200 波特率记录串口。缺少实机时，报告本地验证范围并保留待测项目。

1. <b>验证板型与模型。</b> 在构建使用的 sdkconfig 中核对 <code>CONFIG_BOARD_TYPE_XIAOBAN_LCD=y</code>、<code>CONFIG_USE_MULTINET=y</code>、<code>CONFIG_SR_MN_CN_MULTINET7_QUANT=y</code>。从项目根运行 <code>python tools/srmodels_dump.py firmware/xiaozhi_wake_xiaoban/srmodels_xiaoban.bin</code>，检查 fst、mn7\_cn 和 wn9。模型包内容与板上实测分开记录。
2. <b>划分识别和状态机。</b> 找 <code>MultiNet wake ready</code>、<code>MultiNet hit</code> 和之后的设备状态。未命中时核对注册词使用 <code>xiao ban</code> 等拼音，以及有没有 <code>mn phrase rejected</code>。已有命中但没回应时跟踪 listening、connecting、speaking。TIMEOUT 清理识别器；只在 DETECTED 且候选数大于零时计数。
3. <b>核对复习入口。</b> 先用测试数据库选课，读 <code>GET /api/display.json</code> 的 auto 和 updated\_at。自动唤醒词为“复习”，普通唤醒词为“小伴”。带 consume=1 的确认请求会领取一次自动确认，日常查看选课优先读 <code>/api/selection</code>。普通问候、主动复习、含糊确认、拒绝和再次选课各测一次。
4. <b>定位无声。</b> 将服务器生成的题干与串口实际播报文本对齐。若设备仍在 listening，检查 <code>_speak</code> 是否先发 TTS start，再发 FIRST、Opus 帧和 LAST。若已经进入 speaking，检查音频帧数、采样率与功放通路。
5. <b>定位判分或显示异常。</b> 在测试会话调用 <code>POST /api/start</code> 和 <code>POST /api/answer_text</code>，记录状态码、qid、say。若每次都说没听清，先查 HTTP 错误及拼音声调归一化。检查 <code>display.json</code> 的 rev、card 和 card\_url。card 为 1 时取位图核对 16,200 字节；card 为 0 时应收起图层。
6. <b>定位触摸。</b> 在同一次顶部滑动中依次找 I²C 有效帧、touch 坐标、drawer opened。缺少坐标时，在按住和滑动期间检查接线和事务。已有坐标时，把首、末有效坐标代入手势条件：起点 y 小于 120、向下超过 40 像素、水平偏移小于 160 像素。用一次短点按验证滑动与按钮点击不会同时触发。

输出一条能复查的记录，写明测试输入、固件版本、第一处与预期不符的日志、修复位置，以及复测是否在真机完成。项目路径和历史实测线索见上级交接页。
