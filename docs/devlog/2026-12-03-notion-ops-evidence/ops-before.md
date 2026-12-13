排障、编译烧录、部署回滚的步骤页。每次踩坑后往对应页补一段，不要新建重复页。

## 部署要点

- <b>8092</b>：改 <code>server/xiaoban_service.py</code> → scp 到 <code>/opt/banxue/</code> → <code>py_compile</code> → <code>systemctl restart banxue-xiaoban</code>
- <b>小智服务</b>：改 <code>tutorFlow.py</code> → <code>/opt/xiaozhi-esp32-server-main/main/xiaozhi-server/core/handle/</code> → <code>bash /root/restart_xiaozhi.sh</code>。脚本固定等待约 18 秒，冷启动可能更慢。部署后轮询 8000、8003，两个端口恢复监听后再进行 WebSocket 验证。等待超时先检查 <code>/opt/xiaozhi.log</code>。
- 每次改前先备份到 <code>/root/<日期>-<主题>/</code>，备份后核对 SHA256

## 固件

- 构建工程 <code>C:\xz\xiaoban-voice-20261126</code>；工作区改完先同步再编
- 只刷应用槽：<code>idf.py -p COM8 app-flash</code>（ota\_0 0x310000）
- 刷完抓 40 秒串口：<code>python work/serial_capture.py</code>，确认无 panic 且回到 <code>STATE: idle</code>

<page url="https://app.notion.com/p/4222eafc9ddc815ca1d1ef048017cfbb">
排查小伴的唤醒、无声与字卡不同步
</page>

<page url="https://app.notion.com/p/4222eafc9ddc8116af12ea7d30e9eb79">
给小伴增量编译并只刷当前应用分区
</page>

## 圆屏长文本排障

- 页数与屏幕都要验。若串口有页数但屏幕只画一行，先检查 LVGL 标签是否使用 <code>LV_LABEL_LONG_CLIP</code>。本版按 244 px 安全宽度同时测量和换行，正文标签使用 <code>LV_LABEL_LONG_WRAP</code>。
- 本机调试页依次下发 <code>YW-G3S-U1-L01-P1-M1-Q2</code> 和 <code>MA-G3S-U1-L03-P1-M2-Q5</code>。确认串口的 <code>round UI wrap</code> 行数大于 1，第一道题选项可见，播报完出现 <code>STATE: listening</code>。选项全部挤成一段时，检查语音服务是否删掉了换行，再核对固件对 A/B/C/D 字母分隔的兼容解析。见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。

## 本地后端一键启动与监视

- 双击桌面的 <code>start-xiaoban.cmd</code> 打开终端菜单。输入 <code>0</code> 开启后端、<code>1</code> 关闭后端、<code>2</code> 查看监视、<code>Q</code> 退出菜单。在监视中按 Ctrl+C 返回菜单。Git Bash 入口为 <code>bash scripts/start-all.sh --monitor</code>。启动顺序为伴学 API、网页网关、CosyVoice3、小智语音。
- 监视器显示四路服务活动及 8088、8092、8095、8000/8003 的监听状态。Ctrl+C 退出监视。用 <code>bash scripts/status-all.sh</code> 查看状态，用 <code>bash scripts/stop-all.sh</code> 关闭服务。
- 8095 冲突时检查监听进程是否为 <code>xiaoban_tts_v2.py</code>。旧 WAV 服务与 CosyVoice3 共用该端口。模型冷启动查看 <code>E:\xiaoban-dev\logs\cosyvoice3.log</code>。改动和验证见 <mention url="https://app.notion.com/p/4272eafc9ddc81f48869eb68e909fab0">小伴开发日志｜2026-11-29</mention>。
