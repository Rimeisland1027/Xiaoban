## 真机连接修复与验收
- COM8 真机已连上 Wi-Fi，原应用仍访问 192.168.62.237，昨天未刷的镜像指向 192.168.120.237。经确认，统一固件 OTA、WebSocket、伴学接口、语音下发及字卡地址到电脑 192.168.11.237，重启语音和 8092。新增 TCP 8000、8003、8088 入站规则，限当前本机地址和 192.168.11.0/24。
- 核对 ESP32-S3、分区表和启动槽，完整备份并校验 6 MiB 旧应用。只刷 ota_0（0x310000），哈希校验通过，串口确认新应用启动。未改启动槽或分区表。
- 本机六端口、OTA、家长页、字卡下载通过。真机 192.168.11.101 成功获取 OTA 配置，MultiNet 命中，语音连接建立，服务端发送问候和后续回复，用户确认通过。
- 公网未改。换网仍要核对地址。手机访问、真机字卡及整课流程待验。备份、手动自检和日志见 `docs/devlog/2026-12-12-device/`。
运行 python docs/devlog/2026-12-12-device/check.py 可复核本次局域网地址和服务。此脚本未接入启动菜单。证据见 before.log、after.log、server-proof.log、flash.log、hashes.csv。
如需回退，先重新核对设备、分区和哈希，用 ESP-IDF Python 的 esptool 仅将 ota0.bin 写回 0x310000。旧应用指向 62 网段，恢复旧配置不能保证在当前网络连通。board.h.before、build.h.before 对应工作区和构建工程的板级 config.h，sdkconfig.before 对应构建配置，voice.yaml.before 和 env.sh.before 分别对应语音 data/.config.yaml 及 scripts/env-8092.sh。新增规则名 xiaoban-dev-11-加端口号。配置及 metadata.bin 含敏感信息，仅限本地保管。
