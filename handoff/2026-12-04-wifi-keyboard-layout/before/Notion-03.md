Here is the result of "fetch" for the Page with URL https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0 as of 2026-12-04T02:44:10.978Z:
<page url="https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0">
<ancestor-path>
<parent-database url="https://app.notion.com/p/4222eafc9ddc8161a338d5cfc0e151ff" title="挑战杯 · 小伴伴学机器人｜知识库首页"/>
</ancestor-path>
<properties>
{"title":"03 · 操作手册"}
</properties>
<iconMetadata>null</iconMetadata>
<content>
日常使用本机开发环境。公网部署与应用槽烧录的步骤放在页尾。当前版本与验收范围见 <mention url="https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c">01 · 当前状态与交接</mention>。

## 本地启动与检查

1. 双击桌面 <code>启动小伴.cmd</code>。输入 <code>0</code> 启动、<code>1</code> 停止、<code>2</code> 查看日志、<code>Q</code> 退出菜单。监视窗口按 Ctrl+C 返回菜单。在 <code>E:/xiaoban-dev</code> 的 Git Bash 中也可以运行 <code>bash scripts/start-all.sh --monitor</code>。
2. 启动顺序为伴学 API 8092、网页网关 8088、CosyVoice3 8095、知识图谱 8096、小智语音 8000 和 OTA 8003。菜单的监视能查看全部五项服务。<code>bash scripts/status-all.sh</code> 目前未显示 8096，查知识图谱时看菜单监视或直接查看服务。
3. 桌面《本地调试》收录网页入口。[本机单题练习](http://127.0.0.1:8088/xiaoban/debug.html) 可直接打开。同一局域网的设备用这台电脑当前的局域网地址加 <code>:8088/xiaoban/debug.html</code>。知识地图用 [本机入口](http://127.0.0.1:8088/xiaoban/knowledge.html)。

## 常见故障

- <b>单题页打不开或加载不到题。</b> 先在菜单监视确认 8088 和 8092。页面能开但加载失败时，查看 <code>E:/xiaoban-dev/logs/gateway.log</code> 和 <code>logs/8092.log</code>。换网络后核对桌面入口和设备服务地址。
- <b>知识地图打不开。</b> 在本机检查 <code>http://127.0.0.1:8088/xiaoban/api/knowledge/v1/local/students</code>。如果网关返回 502，再看 8096 监听和 <code>E:/xiaoban-dev/logs/knowledge-service.err</code>。运行库位于 <code>E:/xiaoban-dev/data/knowledge-dev/knowledge.db</code>。
- <b>作答后图谱没有记录。</b> 先按题号确认该题是否已有知识点映射，再核对设备与学生的绑定，最后检查后端记录。单题记录独立于正式整课进度。
- <b>播报正常、文字异常。</b> 先比较单题列表的网页文字和下发给圆屏的文字，再看圆屏日志。若两处都重复，检查题库是否把屏幕背景与含同义背景的播报直接拼在了一起。若下发内容正常但圆屏截断，再查换行与分页。长文本旧版排查见 <mention url="https://app.notion.com/p/4262eafc9ddc81b3bd9cd843a9967e63">小伴开发日志｜2026-11-28</mention>。
- <b>音频无声或起音异常。</b> 确认 8095 的监听进程，查看 <code>E:/xiaoban-dev/logs/cosyvoice3.log</code>。旧 WAV 服务与 CosyVoice3 共用过 8095。现行音频制作和试听方法见 <mention url="https://app.notion.com/p/42b2eafc9ddc811ab278dfbb3f830a54">05 · 语音生成规范</mention>。

<page url="https://app.notion.com/p/4222eafc9ddc815ca1d1ef048017cfbb">
排查小伴的唤醒、无声与字卡不同步
</page>

## 圆屏 Wi-Fi 配网

从屏幕顶部下滑，点「Wi-Fi 配网」，在列表选择 2.4 GHz 网络。需要密码时，点「数字符号」和「英文字母」切换键盘，用「大写／小写」切换字母。输入完成后点「连接」，连接成功会保存并重启。

## 构建与烧录

- 现在的本机构建工程是 <code>E:/xiaoban-dev/firmware/xiaozhi</code>，工具链为 ESP-IDF 5.4.1。修改桌面项目 <code>firmware/xiaozhi_tutor/boards/</code> 后同步到构建工程再编。旧交接中的 <code>C:/xz/xiaoban-voice-20261126</code> 是历史路径。
- 烧录前确认实物串口、当前应用槽、镜像哈希和回退镜像，并取得授权。已记录的设备使用 COM8、<code>ota_0</code> 起始地址 <code>0x310000</code>。烧录后用 <code>python work/serial_capture.py</code> 抓串口，核对启动、运行槽和本次功能。

<page url="https://app.notion.com/p/4222eafc9ddc8116af12ea7d30e9eb79">
给小伴增量编译并只刷当前应用分区
</page>

## 公网维护

现阶段日常开发走本机。确需部署时，先按仓库约定取得确认，并在服务器备份至 <code>/root/<日期>-<主题>/</code>，核对 SHA-256。

- 伴学服务同步 <code>server/xiaoban_service.py</code> 到 <code>/opt/banxue/</code>，通过语法检查后运行 <code>systemctl restart banxue-xiaoban</code>。
- 小智同步 <code>tutorFlow.py</code> 到服务的 <code>core/handle/</code>，运行 <code>bash /root/restart_xiaozhi.sh</code>。等 8000、8003 恢复监听再检查连接。超时看 <code>/opt/xiaozhi.log</code>。
</content>
</page>
