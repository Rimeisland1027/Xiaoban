# 小伴固件重建与编译｜2026-12-02

**状态：原构建工程 `C:\xz\xiaozhi` 不在本机，已用归档 base + 工作区自定义文件在 `E:\xiaoban-dev\firmware\xiaozhi` 重建，`BUILD_EXIT=0`，产出可刷的 `xiaozhi.bin`。未刷机、未写 NVS。**

## 为什么重建

固件 app 描述读出：`project=xiaozhi`、`version=1.4.5`、`IDF=v5.4.1`，最近一次构建 2026-11-28 15:47。源码目录在磁盘上已不存在（C:/E: 全盘搜索无 `C:\xz`、无 `tutor_feed.cc` 的第二份副本），只能重建。

## 重建方法

| 组成 | 来源 |
| --- | --- |
| base 1.4.5 | `E:\挑战杯-整理备份-2026-11-26\项目归档.zip` 内 `xiaozhi-src/xiaozhi-esp32-ai-robot-main`（CMakeLists 的 `PROJECT_VER` 也是 1.4.5） |
| 唤醒词补丁 | 同 zip 的 `docs/devlog/xiaoban-handoff.zip` → `patches/01-*.patch`、`02-*.patch`（MultiNet 第二条唤醒通道，中文命令词"小伴"） |
| 16M 分区 | `03-partitions.csv.patch`：`model` 3MB @0x10000，`ota_0` @0x310000，`ota_1` @0x910000 |
| 自定义源码 | 桌面工作区 `firmware/xiaozhi_tutor/`：`boards/application.cc`→`main/application.cc`、`main/application.h`、`main/protocols/websocket_protocol.cc`（含设备持有证明头）、`boards/xiaoban-lcd/*`（lcd/display/scene/tutor_feed/touch/glyph/text_layout） |
| 板级注册 | 新写：`main/Kconfig.projbuild` 加 `BOARD_TYPE_XIAOBAN_LCD`，`main/CMakeLists.txt` 加 `set(BOARD_TYPE "xiaoban-lcd")` |
| WiFi 兜底 | 工作区的 `ssid_manager.cc`（无已存 WiFi 时用 `你是/123456789` 热点）覆盖到 `managed_components/78__esp-wifi-connect/ssid_manager.cc`，板级目录里的副本删除以免重复符号 |
| sdkconfig | 由 base 的 `sdkconfig.defaults(.esp32s3)` 生成，追加：板型、WebSocket、`CONFIG_USE_MULTINET=y`、`CONFIG_SR_MN_CN_MULTINET7_QUANT=y` |
| 本地地址 | 编入 `ws://192.168.62.237:8000/`、`http://192.168.62.237:8003/xiaozhi/ota/`、`tutor_feed` 的 8088 display URL（这台机器当前 WLAN 地址；原固件是 192.168.179.237，网络变了） |

工具链：ESP-IDF v5.4.1（`C:\esp\esp-idf`），Python 环境 `C:\Users\Administrator\.espressif\python_env\idf5.4_py3.14_env`（`export.bat` 默认找 py3.10，需要先把它加到 PATH）。

## 构建

```bat
set PATH=C:\Users\Administrator\.espressif\python_env\idf5.4_py3.14_env\Scripts;%PATH%
call C:\esp\esp-idf\export.bat
cd /d E:\xiaoban-dev\firmware\xiaozhi
idf.py set-target esp32s3
idf.py build
```

脚本：`E:\xiaoban-dev\firmware\build_xiaoban.bat`，日志 `E:\xiaoban-dev\firmware\build.log`。

## 产物与核对

| 文件 | 大小 | sha256 |
| --- | --- | --- |
| `build/xiaozhi.bin` | 5,315,168 | `bc0b7734…794801` |
| `build/srmodels/srmodels.bin` | 2,972,389 | `34fb1762…bb39d` |
| `build/bootloader/bootloader.bin` | 16,464 | `628bb205…399baa` |
| `build/partition_table/partition-table.bin` | 3,072 | `164c29b7…272b26` |

- **srmodels 与归档原版逐字节相同**（同 sha256），说明唤醒词/MultiNet 模型组合重建正确。
- **分区表与归档原版逐字节相同**，16M 布局一致。
- `xiaozhi.bin` 比 11-28 那版（5,312,416）大 2,752 字节，量级与新增的设备证明头代码/字符串相符。
- app 描述：`1.4.5 / xiaozhi / v5.4.1 / Dec 2 2026 23:11`；二进制内含 `X-Xiaoban-Proof`、`xiaoban-kg-v1`、本地 IP 字符串。
- 编译 0 error；唯一 warning 是上游 `sdkconfig.defaults` 里 `ESP_TASK_WDT_TIMEOUT_S=10` 缺 `CONFIG_` 前缀，无害（沿用原样）。

## 刷写命令（未执行）

```bat
cd /d E:\xiaoban-dev\firmware\xiaozhi
idf.py -p COM8 app-flash          :: 只刷 ota_0（0x310000）
:: 或完整刷：
python -m esptool --chip esp32s3 -b 460800 --before default_reset --after hard_reset ^
  write_flash --flash_mode dio --flash_size 16MB --flash_freq 80m ^
  0x0 build\bootloader\bootloader.bin 0x8000 build\partition_table\partition-table.bin ^
  0xd000 build\ota_data_initial.bin 0x10000 build\srmodels\srmodels.bin 0x310000 build\xiaozhi.bin
```

## 未做 / 风险

- **未刷机**；刷前按硬规则需确认。
- **NVS 里还没有 `kg_proof`**：设备连上后不会发证明头，桥接仍拒绝。需要一个写 NVS 的办法（`nvs_partition_tool` 改 0x9000 分区，或后续加"串口/NVS 发放"路径）。
- sdkconfig 是重建版：板型、分区、模型已对齐，但显示/日志/字体等逐项值没有原 sdkconfig 可比，不保证与线上固件逐字节等价。
- 本地 IP 已烤进固件；换网段要重编或改 OTA 配置。
- 构建工程里 `main/boards/xiaoban-lcd/ssid_manager.cc` 已删除，改动落在 `managed_components/78__esp-wifi-connect/ssid_manager.cc`；`git clean`/重拉组件会丢这处改动，已在本页留记录。

## 23:20–23:30 实机 bring-up 记录

- 已刷 `xiaozhi.bin` 到 ota_0 两次（第一次仅重建版，第二次加开发期 proof + 唤醒词改拼音），`Hash of data verified`，回滚文件为工作区 `xiaoban-round-ui-localdev-20261128.bin`（设备 0x310000 前 4KB 与该文件一致）。
- 首次刷入后串口出现 `MN_COMMAND: invalid command, please check format, 小伴`：MultiNet 中文命令词被拒。改为拼音 `xiao ban` / `xiao ban xiao ban` / `ni hao xiao ban` 后错误消失，串口实测 `MultiNet hit: id0=2 prob=0.90 str= xiao ban xiao ban`，唤醒恢复。
- 开发期 proof：新增 `CONFIG_XIAOBAN_KG_PROOF`（默认空），NVS 无 `kg_proof` 时回退到编译期值；本次 proof 在 `E:\xiaoban-dev\firmware\kg_proof.txt`，绑定文件 `E:\xiaoban-dev\data\knowledge-dev\bindings.json`。生产应写 NVS 并保持该配置为空。
- 服务端：`E:\xiaoban-dev\data\knowledge-dev\knowledge.db` 已迁移并导入试点目录，发放家长/设备凭据，写了选课；8096 以该库启动；小智语音服务用 `XIAOBAN_KG_BINDINGS=E:/xiaoban-dev/data/knowledge-dev/bindings.json` 启动（8000/8003）。
- `data/.config.yaml` 的 websocket/vision_explain 由 192.168.179.237 改为当前 192.168.62.237（备份在 `docs/devlog/2026-12-02-firmware-rebuild/.config.yaml.before`）。
- Windows 防火墙原有 `xiaoban-dev-*` 规则只放行 192.168.137/179 网段；新增 `xiaoban-dev-62-8000/8003/8088`（RemoteIP 192.168.62.0/24）。
- 设备曾连 `你是` 热点（IP 192.168.62.101）并成功 OTA（23:23:36，服务端日志有记录）；随后又连上 `vivo S17t`（IP 192.168.14.101），与 PC 不同网段，OTA/WS 全部超时。**下一步需让设备与 PC 在同一网段**。
- 时钟：设备重启后时钟回到 1970，须 OTA 成功后由 `server_time` 校准才会发 proof（串口 `Knowledge proof skipped: device clock is not synced`）。这是设计内的 fail closed：先连上服务再复习。

## 尚未做

- 设备回到 192.168.62.0/24 后，喊「小伴小伴」→「开始复习」，验证 proof 通过、8096 建会话、页面出现答题。
- 语音服务目前是一次性手工启动（带 env），没有改 `start-xiaozhi.sh`；重启控制台会丢 `XIAOBAN_KG_BINDINGS`，需要决定是否固化。
