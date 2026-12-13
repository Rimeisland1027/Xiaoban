# 03 · 操作手册

[Notion 原页](https://app.notion.com/p/4242eafc9ddc815680ecff36a1f7e9f0) · 导出于 2026-11-28（Asia/Tokyo）

Notion 最后编辑时间（UTC） `2026-11-27T13:44:55.530Z`

排障、编译烧录、部署回滚的步骤页。每次踩坑后往对应页补一段，不要新建重复页。

## 部署要点

- **8092**：改 `server/xiaoban_service.py` → scp 到 `/opt/banxue/` → `py_compile` → `systemctl restart banxue-xiaoban`
- **小智服务**：改 `tutorFlow.py` → `/opt/xiaozhi-esp32-server-main/main/xiaozhi-server/core/handle/` → `bash /root/restart_xiaozhi.sh`。脚本固定等待约 18 秒，冷启动可能更慢。部署后轮询 8000、8003，两个端口恢复监听后再进行 WebSocket 验证。等待超时先检查 `/opt/xiaozhi.log`。
- 每次改前先备份到 `/root/<日期>-<主题>/`，备份后核对 SHA256

## 固件

- 构建工程 `C:\xz\xiaoban-voice-20261126`；工作区改完先同步再编
- 只刷应用槽：`idf.py -p COM8 app-flash`（ota\_0 0x310000）
- 刷完抓 40 秒串口：`python work/serial_capture.py`，确认无 panic 且回到 `STATE: idle`

- [排查小伴的唤醒、无声与字卡不同步](%E5%94%A4%E9%86%92%E6%97%A0%E5%A3%B0%E4%B8%8E%E5%AD%97%E5%8D%A1%E6%8E%92%E9%9A%9C.md)

- [给小伴增量编译并只刷当前应用分区](%E5%A2%9E%E9%87%8F%E7%BC%96%E8%AF%91%E4%B8%8E%E5%BA%94%E7%94%A8%E6%A7%BD%E7%83%A7%E5%BD%95.md)
