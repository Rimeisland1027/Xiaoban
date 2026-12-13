# 2026-11-28 真机联调 DEV-ONLY 固件改动

本目录保存 `C:\xz\xiaoban-voice-20261126` 在打开发补丁前的原文件：

| 原文件 | 说明 |
| --- | --- |
| `wifi_board.cc.orig` | `main/boards/common/wifi_board.cc` |
| `tutor_feed.cc.orig` | `main/boards/xiaoban-lcd/tutor_feed.cc` |
| `sdkconfig.orig` | `sdkconfig` |

## 开发补丁内容（仅此一次联调，勿进生产）

1. `wifi_board.cc`：`SsidManager::GetInstance()` 后插入 `ssid_manager.AddSsid("<Windows 热点>", "<密码>")`。
2. `tutor_feed.cc`：`DISPLAY_URL` 改为 `http://192.168.137.1:8088/xiaoban/api/display.json`。
3. `sdkconfig`：`CONFIG_OTA_VERSION_URL` / `CONFIG_WEBSOCKET_URL` 改为 `192.168.137.1`，`CONFIG_OTA_ALLOW_HTTP=y`。

工作区 `firmware/xiaozhi_tutor/boards/` **未**写入这些开发地址，生产默认仍为公网。

## 产物

- 开发镜像：`../../firmware/xiaozhi_tutor/xiaoban-localdev-20261128.bin`（3,845,792 B，sha256 `6116ece6…`）
- 构建日志：`E:\xiaoban-dev\logs\fw-build-20261128.log`
- 刷前读回：`ota_0-20261128-readback.bin`（sha256 `b3f6d320…`）

## 还原

```bash
cd /c/xz/xiaoban-voice-20261126
cp /c/Users/Administrator/Desktop/挑战杯/docs/devlog/2026-11-28-local-migration/firmware-dev/wifi_board.cc.orig main/boards/common/wifi_board.cc
cp /c/Users/Administrator/Desktop/挑战杯/docs/devlog/2026-11-28-local-migration/firmware-dev/tutor_feed.cc.orig main/boards/xiaoban-lcd/tutor_feed.cc
cp /c/Users/Administrator/Desktop/挑战杯/docs/devlog/2026-11-28-local-migration/firmware-dev/sdkconfig.orig sdkconfig
```

设备回滚到 11-27 调试镜像：

```bash
esptool --chip esp32s3 -p COM8 write-flash 0x310000 \
  "C:\Users\Administrator\Desktop\挑战杯\handoff\2026-11-28-local-migration\ota_0-20261128-readback.bin"
```
