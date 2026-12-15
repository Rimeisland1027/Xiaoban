## 小伴圆屏旋转 180 度（2026-12-15）

按屏幕倒装使用：显示内容旋转 180 度，触摸坐标同步旋转 180 度，避免字正了但按键/滑动方向反了。

### 依据

- 已核对 Notion「00 · 开工必读」「01 · 当前状态与交接」「02 · 开发日志」12 月 14 日页、「03 · 操作手册」「04 · 交付与证据」。
- 本地核对 `docs/devlog/2026-12-14-log.md` 与 `docs/devlog/2026-12-14-keyboard/`、`docs/devlog/2026-12-14-touch-area/`、`docs/devlog/2026-12-14-reliability/`。

### 改动

- `firmware/xiaozhi_tutor/boards/config.h`
  - 新增 `DISPLAY_ROTATE_180 1`。
  - `DISPLAY_MIRROR_X`、`DISPLAY_MIRROR_Y` 由它推导，均为 true；`DISPLAY_SWAP_XY` 仍为 false。ST77916 的 MX+MY 组合相当于旋转 180 度，不交换宽高。
- `firmware/xiaozhi_tutor/boards/xiaoban_display.cc`
  - `IndevRead` 读取 CST816 坐标后，按下状态下做 `x = width_ - 1 - x`、`y = height_ - 1 - y`，把触摸点映射到旋转后的界面。CST816 抬手不返回坐标，因此只在 pressed 时翻转，滑动起点/终点仍用同一套界面坐标。
- 以上两个文件已同步到构建工程 `E:/xiaoban-dev/firmware/xiaozhi/main/boards/xiaoban-lcd/`，同步后哈希一致。未改小智语音、8092 服务、网页、题库和配置。

### 本机 / 编译

- 在 `E:/xiaoban-dev/firmware/xiaozhi` 用 `E:/xiaoban-dev/firmware/build_xiaoban.bat` 编译，`BUILD_EXIT=0`。
- 新镜像 `build/xiaozhi.bin`：5,344,704 字节（0x518dc0），SHA-256 `CE391863F2A1D456969A785D49BADEF4DD417ACD61206BF9DB6F376F53B0B384`。
- 新 ELF SHA-256 `4250A5C4E30123AF260DB319083F69B7DDCAD485E6AD1E070D0F5C1A005AA531`。
- 编译日志、镜像、源码修改前备份都在本目录。

### 真机

- 目标核对：COM8，ESP32-S3 rev v0.2，8 MB PSRAM，MAC `1c:29:04:36:66:80`；otadata 第 0 项 seq=1；`ota_0` 起始地址 `0x310000`，分区大小 6 MiB。`build/app-flash_args` 只有 `0x310000 xiaozhi.bin`。
- 刷前读回：6 MiB `ota_0` 存为 `rollback-ota_0.bin`，SHA-256 `C35CF2DA6FB03728DADE02427164661D3A1B8258E0D219D01EBA7767A15FAD10`；它的前 5,344,672 字节与上一版 `build/xiaozhi.bin`（12 月 14 日 reliability 版，SHA-256 `6D1393D8211FD10BF6C0257011E8956E6912DE8C6D2342E905038FA6D329265B`）完全一致。otadata 读回为 `rollback-otadata.bin`。
- 只写 `ota_0`（`0x310000`，esptool 参数与 `app-flash_args` 一致）：写入 5,344,704 字节，日志 `Hash of data verified`（`flash.log`）。随后 `verify_flash` 对新镜像回读校验：`-- verify OK (digest matched)`（`verify.log`）。
- 复位后串口抓 28 秒（`boot.log`）：
  - `ELF file SHA256: 4250a5c4e...`，与本次 ELF 一致；
  - `XiaobanScene: round UI ready`、`XiaobanDisplay: drawer built`、`ST77916 display ready`；
  - `Cst816Touch: first CST816 data frame`；
  - Wi-Fi 获取 `192.168.11.101`；
  - OTA 访问 `http://192.168.11.237:8003/xiaozhi/ota/`，回包 `Current is the latest version`、`Running partition: ota_0`；
  - `MultiNet wake ready`、`STATE: idle`，无 panic。
- **尚未肉眼确认**：屏幕方向是否正、文字/图形是否倒置、触摸点选和上下滑抽屉是否准确。串口只能证明固件启动、运行槽和触摸/显示屏初始化正常，不能证明实屏观感与触摸命中。

### 本机服务

- 通过 `E:/xiaoban-dev/scripts/xiaoban_services.ps1 start` 无窗口启动：8092（PID 23728）、8096（23624）、8088（5584）、8095 CosyVoice3（PID 2348）、8000/8003 小智语音（21672）。
- 端口均在监听；`8092 /api/health` 返回 200，`8095 /health` 返回 ready，`8088 /xiaoban/`、单题调试页和 `/xiaoban/api/knowledge/v1/local/students` 返回 200。UDP 38088 与 5353 有监听。真机启动日志已访问到本机 8003 OTA。
- 未部署公网。

### 回退

- 回退源文件：`before/config.h.ws`、`before/xiaoban_display.cc.ws`（构建工程对应备份为 `.build`）。把这两个文件放回工作区和构建工程，重新编译即可恢复原方向和原触摸映射。
- 回退镜像：刷前 6 MiB 读回 `rollback-ota_0.bin`，可写回 `0x310000` 并重启；上一版构建镜像也在 `before/xiaozhi-reliability.bin`。
- 本机服务回退：`powershell -NoProfile -ExecutionPolicy Bypass -File E:/xiaoban-dev/scripts/xiaoban_services.ps1 stop`。
