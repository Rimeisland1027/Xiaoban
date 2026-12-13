# 连热点后呼叫报错、下拉显示“正在搜索服务器” · 2026-12-13

## 现象

用户把机器人连到热点「你是」后，喊「小伴」呼叫提示错误；下拉抽屉一直显示“正在搜索服务器”。

## 排查

| 检查 | 结果 |
| --- | --- |
| 电脑网络 | WLAN 2 = 192.168.11.237，SSID「你是」，网络类别 Private |
| 设备网络 | 串口显示 SSID「你是」，IP 192.168.11.101，网关 192.168.11.147 |
| 互通 | 电脑 ping 设备 33–151 ms 正常，同一网段 |
| 服务 | 六端口在跑，8092/8088/8096/8095/8003 健康检查 200 |
| 发现服务 | UDP 38088 在听；用合法 nonce 从本机发 `XB1 <mac> <32hex>` 能收到带 HMAC 的回复 |
| 防火墙 | `Xiaoban-WLAN-discovery-TCP/UDP` 两条规则只允许 `...uv\python\cpython-3.12.15...\pythonw.exe` |
| 实际进程 | 网关/判题/知识服务是以 `python.exe` 启动的，和规则里的程序对不上 |

结论：**设备发出的 UDP 发现包被 Windows 防火墙挡了**，不是网络不通，也不是固件坏了。呼叫报错是因为设备拿不到/用不上服务器地址，抽屉就停在“正在搜索”。

## 修复

1. 新增入站规则（管理员）：
   `Xiaoban-WLAN-discovery-UDP-exe`，程序 `...uv\python\cpython-3.12.15...\python.exe`，UDP 38088,5353，RemoteAddress LocalSubnet，Profile Any，Allow。
   原 `Xiaoban-WLAN-discovery-*` 两条保留，未改。
2. 网关继续以无窗口方式运行，发现线程随 `local_gateway.py` 启动（`lan_discovery.serve()`）。

## 服务启动方式（顺带修掉的问题）

`start-all.sh` 里的 `detach-run.py` 在本环境不可靠：它用 venv 的启动器拉起服务，启动器退出后子进程被一起终止（用一条 `sleep` 子进程复现过）。表现是脚本报“已启动”，几秒后端口没了。

改用 WMI + 无窗口启动器：

- 新增 `E:/xiaoban-dev/scripts/run_service.py`（本地运行文件，不进仓库）：按服务名设置环境变量、把 venv 的 `site-packages` 和 DLL 目录注入 `sys.path`/PATH，再用 `runpy` 运行目标脚本；用 `pythonw.exe` 启动，没有控制台窗口。
- 启动命令：`pythonw.exe -B E:\xiaoban-dev\scripts\run_service.py <8092|8088|8096|8000>`，经 `work/start-svc.ps1`（WMI `Win32_Process.Create` + `ShowWindow=0`）创建，进程独立于调用方。
- TTS 继续用项目自带的 `cosyvoice3-service.ps1 start`（`Start-Process -WindowStyle Hidden`）。

### 期间的失误

中途用“WMI + `native-*.cmd` 包装器”启动，每个服务开了一个 `cmd.exe` 窗口，反复重试后桌面上堆了一屏，用户截图指出。已全部关闭；`E:/xiaoban-dev/run/native-*.cmd` 不再使用，后续统一走 `run_service.py`。

## 验证

- 六端口：8000/8003、8088、8092、8095、8096 都在听；8092 `/api/health`、8088 页面、8096 学生接口、8095 `/health`、8003 OTA 均 200。
- 串口抓到（设备重启后）：
  `I (9660) XiaobanLAN: Verified server 192.168.11.237`
  随后 `EspHttp: Opening HTTP connection to http://192.168.11.237:8003/xiaozhi/ota/`
- 说明发现与 OTA 都通了。

## 状态

- 本机：已修，服务无窗口运行。
- 真机：发现与 OTA 已在串口确认；**呼叫和抽屉文案还需要用户再试一次确认**，没有写成已通过。
- 公网：未动。固件：未改、未刷。

## 待办

- 用户再呼叫一次，确认不再报错、抽屉显示地址。
- 把 `run_service.py` 的启动方式写进操作手册（03），并把 `native-*.cmd` 清掉或标记停用。
- 发现规则后续可以改成按“程序路径 + 端口”维护一处，避免换解释器又对不上。
- 若换热点，仍需两端同网；访客隔离/AP 隔离会让发现失效，这条没变。
