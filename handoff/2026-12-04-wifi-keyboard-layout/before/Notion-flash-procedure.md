Here is the result of "fetch" for the Page with URL https://app.notion.com/p/4222eafc9ddc8116af12ea7d30e9eb79 as of 2026-11-24T11:17:16.938Z:
<page url="https://app.notion.com/p/4222eafc9ddc8116af12ea7d30e9eb79">
<ancestor-path></ancestor-path>
<properties>
{"skill_description":"","skill_files":[],"title":"给小伴增量编译并只刷当前应用分区"}
</properties>
<iconMetadata>null</iconMetadata>
<content>
适用于同一块小伴圆屏板、相同模型与分区布局，仅变更应用代码的情况。准备当前构建工程、对应工具链、板子串口和待烧写镜像。将本次判断用到的路径、芯片、分区和哈希记入交接记录。

1. <b>核对源码。</b> 从当前构建工程复制隔离工作副本。将桌面项目 <code>firmware/xiaozhi_tutor/boards</code> 下的 config、cst816\_touch、xiaoban\_display、xiaoban\_lcd 和 tutor\_feed 文件映射到 <code>main/boards/xiaoban-lcd/</code>；同目录的 <code>application.cc</code> 对应 <code>main/application.cc</code>，<code>ssid_manager.cc</code> 对应 Wi-Fi 托管组件。唤醒补丁中的 <code>wake_word_detect.{h,cc}</code> 对应 <code>main/audio_processing/</code>。
2. <b>生成镜像。</b> 在 ESP-IDF 5.4.1 环境核对板型和 MultiNet 配置，使用 <code>idf.py build</code>；新增板级源文件后先 <code>idf.py reconfigure</code>。若复用已有构建产物，确保工具链、配置、依赖与原构建一致，重新编译所有受影响的翻译单元，特别留意板级类成员大小变化对构造方的影响。链接完成后运行 <code>python -m esptool --chip esp32s3 image_info 应用镜像.bin</code>，检查校验和与验证哈希。
3. <b>确认要写入哪一槽。</b> 用 <code>python -m serial.tools.list_ports -v</code> 确认串口。读取实际分区表及 otadata，与构建清单和运行槽日志比对，同时核对镜像大小。对于本项目已验证过的布局，分区表在 0x8000，otadata 在 0xd000，ota\_0 在 0x310000，ota\_1 在 0x910000，各应用槽为 6 MiB。换板、换布局或当前槽不明时重新取证。
4. <b>保留回退镜像。</b> 读取当前应用槽并核对先前构建文件；若先前构建与实物不同，保留实物读回结果。核对本次授权包含覆盖应用与重启后，仅将已校验应用写到确认的起始地址。本次示例为 <code>python -m esptool --chip esp32s3 -p COM9 -b 921600 write_flash 0x310000 firmware/xiaozhi_tutor/xiaoban-app.bin</code>。
5. <b>验收。</b> 记录 esptool 的写入字节数与 Hash of data verified。通过 115200 波特率核对启动 ELF 哈希与产物、实际运行槽、显示、Wi-Fi、idle 和 MultiNet ready。根据改动检查触摸、语音或字卡。编译校验、成功启动和现场功能验收分别记录。

若启动失败，用串口异常与对应 ELF 定位。若需恢复，在相同应用槽使用已核对的回退镜像，并重新核对启动日志。
</content>
</page>
