## 小伴局域网自动发现 · 12 月 12 日
- 电脑和机器人连入同一个允许设备互访的 Wi-Fi，开启本机服务。机器人用 xiaoban.local 和 UDP 查找电脑，以设备绑定密钥校验回复，缓存上次成功地址。OTA、语音、圆屏和字卡使用发现的地址。换网无需手填 IP。新 Wi-Fi 仍需配网，下拉可查看网络、服务器地址和延迟，也可点「重新搜索服务器」。
- 本机已同步网关、OTA 和构建工程。97 项服务端测试通过。COM8 仅刷 ota_0，写入校验通过。真机 192.168.11.101 自动确认 192.168.11.237，OTA 和唤醒模块启动成功。网关停七秒再启动后真机自行重连。单题调试 YW-G3S-U1-L01-P1-M1-Q1 字卡渲染、播报、恢复聆听通过。
- 仅在当前 Wi-Fi 实测。下一步两端一起换到第二个热点，确认地址更新，再测下拉操作和「开始今日复习」完整语音流程。访客隔离或禁用局域网发现时可能无法连接。未部署公网。备份与证据见 docs/devlog/2026-12-12-discovery/。

本机新增 Xiaoban-WLAN-discovery-TCP、Xiaoban-WLAN-discovery-UDP 两条 Windows 入站规则，限制为本机运行的 pythonw.exe、无线接口、本地子网，TCP 8000/8003/8088，UDP 5353/38088，所有网络配置文件。只在可信网络使用。原固定地址配置保留。服务端发现逻辑见 server/lan_discovery.py，随 local_gateway.py 启动，OTA 修改副本见本目录 ota_handler.py。
回退前重新核对设备、应用槽及镜像。before/xiaozhi.bin 为原应用 7BB93E86 开头，new.bin 为此次 9FC3813C 开头。原应用仅恢复 0x310000。before 下同名文件对应工作区 boards、main/protocols、server/local_gateway.py 及 E 盘 core/api/ota_handler.py，回退需同步运行副本、重启网关和语音并停用上述两条新增规则。新文件 main/xiaoban_lan.h、server/lan_discovery.py、server/test_discovery.py 回退后不再使用。未覆盖 Wi-Fi 凭据或分区表。
实测见 after.log、check.log、recover.log、card.log、tests.log。固件及备份含本机绑定信息，请勿公开。
