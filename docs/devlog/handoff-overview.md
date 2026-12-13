# HANDOFF — xiaozhi 固件「小伴」唤醒词改造

> 交接对象：下一个接手的 agent / 人
> 生成时间：2026-11-22 19:2x（Asia/Shanghai）
> 一句话：**板子已经烧好"喊小伴能醒"的固件，静音不误唤醒；还差真人喊话实测与误唤醒率统计。**

---

## 0. TL;DR（3 行读懂）

1. 实物板子跑的是小智开源固件（`C:\xz\xiaozhi`，ESP-IDF 5.4.1），原生唤醒词是「你好小智」，WakeNet 的唤醒词固化在 `wn9_data/wn9_index` 量化权重里，改字符串无效（只是标签）。
2. 采用 **ESP-SR MultiNet 中文命令词** 做第二条唤醒通道：`esp_mn_commands_add(id,"小伴")`，汉字直接加、内部转拼音、**免训练**。已改 2 个源文件 + 扩容分区表，编译通过并已烧录到 COM8。
3. 修掉一个 bug：`detect()` 返回 2（TIMEOUT）被误当命中 → 静音每 6 秒假唤醒一次。现只认 `ESP_MN_STATE_DETECTED && num>0`，静音 25 秒零误唤醒。

---

## 1. 机器与环境事实

| 项 | 值 |
|---|---|
| 工程目录（工作副本） | `C:\xz\xiaozhi`（**不是** `Desktop\挑战杯\xiaozhi-src\...`，那份没构建过） |
| 原仓库备份 | `C:\xz\xiaozhi\wake_xiaoban_backup\`（4 个 `.orig`） |
| ESP-IDF | `C:\esp\esp-idf`，v5.4.1，`export.bat` 可用 |
| 串口 | `COM8`（USB-SERIAL CH340，VID_1A86&PID_7523） |
| 目标芯片 | ESP32-S3，16 MB flash，8 MB OCT PSRAM |
| 构建脚本 | `C:\esp\build_xiaoban.bat` → 日志 `C:\esp\build_xiaoban.log` |
| 烧录脚本 | `C:\esp\flash_xiaoban.bat` → 日志 `C:\esp\flash_xiaoban.log` |
| 构建结果 | `xiaozhi.bin = 0x231de0`，`BUILD_EXIT=0` |
| 烧录结果 | model 分区 2972392 B @0x10000，`Hash of data verified`，`FLASH_EXIT=0` |
| 服务端（现成） | `111.170.151.30:8000`（WebSocket），HTTP 8090 |

---

## 2. 逆向结论（已验证，带证据）

对象：`C:\xz\xiaozhi\build\srmodels\srmodels.bin`（烧到 `model` 分区 `0x10000`）。

### 2.1 包格式（`esp-sr/model/pack_model.py` 注释 + 实测吻合）

```
model_pack_t { int32 model_num; model_info_t info[model_num]; ...files... }
model_info_t { char model_name[32]; int32 file_number; {char file_name[32]; int32 start; int32 len;} files[n]; }
```
实测旧包 `291042 = 4 + (36+40*3) + 289638 + 1200 + 44`，完全对得上。

### 2.2 唤醒词字符串 = 纯标签

`esp-sr/src/model_path.c: get_wake_words_from_info()`：把 `_MODEL_INFO_` 按 `_` 切分，取 **第 3、7、11…（`i % 4 == 3`）个 token** 作为唤醒词。
旧包内容：`wakenet9l_tts1h8_你好小智_3_0.631_0.635` → 上报「你好小智」。
**改成「小伴」只改日志与上报文本，声学目标不变。**

### 2.3 模型选择发生在编译期

`sdkconfig: CONFIG_SR_WN_WN9_*` → `esp-sr/model/movemodel.py` 按名字拷 `model/wakenet_model/<name>` → `pack_model.py` 打包 → 烧 `model` 分区。
运行时 `main/audio_processing/wake_word_detect.cc:38-51` 用 `esp_srmodel_init("model")` 扫分区、按 `wn9` 前缀挑模型，**取打包顺序里最后一个**。

### 2.4 官方留了自定义槽位

`managed_components/espressif__esp-sr/model/wakenet_model/wn9_customword/` 存在，但当前内容是占位模型：
`_MODEL_INFO_ = 'WakeNet9_v1h24_小爱同学_3_0.620_0.627'`。
即：`CONFIG_SR_WN_WN9_CUSTOMWORD=y` 只决定"打包这个目录"，**目录里放谁的权重就唤醒什么词**。

### 2.5 MultiNet 是免训练的第二条路

`mn7_cn`（2.66 MB）随组件下发，API（`src/include/esp_mn_speech_commands.h`）：
`esp_mn_commands_add(id, "汉字")` → `esp_mn_commands_update()`，内部走拼音 FST，任意中文词可用。

---

## 3. 改动清单（4 处，全部已实装并编译通过）

### 3.1 `main/audio_processing/wake_word_detect.h`
- 条件编译引入 `esp_mn_iface.h / esp_mn_models.h / esp_mn_speech_commands.h`
  （`#if defined(CONFIG_SR_MN_CN_MULTINET7_QUANT) || defined(CONFIG_SR_MN_CN_MULTINET6_QUANT)` → `#define XIAOBAN_MN_WAKE 1`）
- 新增成员 `mn_iface_ / mn_data_ / mn_chunk_ / mn_input_ / mn_last_hit_us_`
- 新增方法 `InitMultiNetWake() / DetectMultiNetWake() / AddCustomWakeWords()`（后者 public，可运行时换词）

### 3.2 `main/audio_processing/wake_word_detect.cc`
- `Initialize()` 末尾调 `InitMultiNetWake()`：`esp_mn_handle_from_name("mn7_cn")` → `create("mn7_cn", 6000)` → `esp_mn_commands_alloc/clear` → 加三条命令词 `小伴`、`小伴小伴`、`你好小伴` → `esp_mn_commands_update()`（并打印被拒绝的短语）→ 取 `get_samp_chunksize()`。
- `AudioDetectionTask()` 里在 AFE `fetch()` 之后，把 `res->data`（16k 单声道处理后音频）按 chunk 攒进 `mn_input_` 喂 `detect()`；**只在 `res->state == ESP_MN_STATE_DETECTED && res->num > 0` 时算唤醒**；TIMEOUT 只 `clean()`。
- 命中后：`StopDetection()` → `last_detected_wake_word_ = "小伴"` → 复用原 `wake_word_detected_callback_`（后续连服务器、上送唤醒音频全不变）。
- 1.5 s 防抖（`mn_last_hit_us_`），防抖期间丢弃音频防止缓冲增长。

### 3.3 `partitions.csv`（分区表变了 → 必须整片烧）
```
model, data, spiffs, 0x10000,  0x300000,   # 原 0xF0000，新包 0x2D5AE5 装不下
ota_0, app,  ota_0,  0x310000, 6M,
ota_1, app,  ota_1,  0x910000, 6M,
```

### 3.4 `sdkconfig`
```
CONFIG_USE_MULTINET=y
CONFIG_SR_MN_CN_MULTINET7_QUANT=y
# 保留 CONFIG_SR_WN_WN9_NIHAOXIAOZHI_TTS=y 作为备用唤醒词
```

补丁文件：`patches\01..04`（标准 `git diff --no-index --no-prefix` 格式，`-p1` 可用；另有 `patches\ALL-IN-ONE.patch` 一次看全）。
完整改后文件：`files\wake_word_detect.h / .cc / partitions.csv`（**以完整文件为准**，补丁只是个 diff）。

### 3.5 补丁可应用性（已干跑验证）

在原始工程树上（`wake_xiaoban_backup\*.orig` 还原出来的副本）实测：

```
APPLIED 01-wake_word_detect.h.patch
APPLIED 02-wake_word_detect.cc.patch
APPLIED 03-partitions.csv.patch
APPLIED 04-sdkconfig.patch
```

应用后与真实改动文件**逐字节比对内容一致**（换行符差异来自本机 `core.autocrlf=true`，可忽略；想消除就 `git config core.autocrlf false` 再 apply）。

```bat
:: 在 xiaozhi 工程根目录
git apply -p1 ..\handoff\patches\01-wake_word_detect.h.patch
git apply -p1 ..\handoff\patches\02-wake_word_detect.cc.patch
git apply -p1 ..\handoff\patches\03-partitions.csv.patch
git apply -p1 ..\handoff\patches\04-sdkconfig.patch
:: 或者偷懒：直接覆盖完整文件
copy /Y ..\handoff\files\wake_word_detect.h  main\audio_processing\
copy /Y ..\handoff\files\wake_word_detect.cc main\audio_processing\
copy /Y ..\handoff\files\partitions.csv      .
```

---

## 4. 构建 & 烧录（原样可复跑）

```bat
:: 构建
cmd /c C:\esp\build_xiaoban.bat
:: 看结果
findstr /C:"binary size" /C:"BUILD_EXIT" C:\esp\build_xiaoban.log

:: 烧录（分区表变了，必须全量；不要 OTA）
cmd /c C:\esp\flash_xiaoban.bat
findstr /C:"Hash of data verified" /C:"FLASH_EXIT" C:\esp\flash_xiaoban.log
```

烧录偏移（`idf.py flash` 自动）：
`0x0 bootloader | 0x8000 partition-table | 0xd000 ota_data_initial | 0x10000 srmodels.bin | 0x310000 xiaozhi.bin`

`files\` 里给了成品二进制，若不动代码可直接 esptool 烧：
```bat
python -m esptool --chip esp32s3 -p COM8 -b 460800 write_flash ^
  0x0 files\bootloader.bin 0x8000 files\partition-table.bin 0xd000 files\ota_data_initial.bin ^
  0x10000 files\srmodels_xiaoban.bin 0x310000 files\xiaozhi_xiaoban.bin
```

---

## 5. 运行验证

### 5.1 已验证（串口实录见 `logs\serial-verification.md`）
```
I (4440) WakeWordDetect: Model 0: fst
I (4450) WakeWordDetect: Model 1: mn7_cn
I (4450) WakeWordDetect: Model 2: wn9_nihaoxiaozhi_tts
Quantized MultiNet7:rnnt_ctc_2.0, name:mn7_cn, (Nov  5 2024 16:02:48)
I (5720) WakeWordDetect: MultiNet wake ready: model=mn7_cn chunk=512
```
- 三个模型全部从 `model` 分区加载成功；
- 静音 25 秒零 `MultiNet hit`；
- 模型包解析（`tools\srmodels_dump.py`）显示 `model_num=3`：fst / mn7_cn / wn9_nihaoxiaozhi_tts。

### 5.2 真命中时的目标日志（**尚未由人实测**）
```
I (xxxxx) WakeWordDetect: MultiNet hit: id0=1 prob=0.9x str=小伴
I (xxxxx) WakeWordDetect: Wake word detected (multinet): 小伴
I (xxxxx) Application: STATE: connecting
```

---

## 6. 已知问题 / 待办（按优先级）

1. **【必做】真人喊话实测**：对着板子喊「小伴」「小伴小伴」「你好小伴」，确认出现 `MultiNet hit`。当前机器无人在板子旁边，这一步没做。
2. **【必做】误唤醒率**：播放 30 min 课堂录音/电视声，数 `MultiNet hit` 次数。两字词天生偏高；如过多，先把单字命令 `小伴` 从 `InitMultiNetWake()` 里删掉，只留 `小伴小伴`/`你好小伴`。
3. **监视窗口没开成**：本机 `pwsh` 在新开控制台里启动时因控制台宽度崩（`totalWidth -17`），`pyserial` 也没装（pip 被中断）。替代方案（任一）：
   - 开一个普通 CMD 窗口手动跑：`C:\esp\esp-idf\export.bat` → `cd /d C:\xz\xiaozhi` → `idf.py -p COM8 monitor`（退出 `Ctrl+]`）
   - `python -m pip install pyserial` 后可自写脚本读 COM8 115200（UTF-8 解码，否则中文显示成 `?`）
   - 注意：monitor 会占用 COM8，先关掉再让别的程序读串口。
4. **CPU/误触优化（可选）**：`mn7_cn` 常开流式识别占用 PSRAM/CPU。需要省资源时给 `DetectMultiNetWake` 调用加 `res->vad_state == AFE_VAD_SPEECH` 条件（代价是可能吃掉词头 100–200 ms）。
5. **文案/申报书对齐**：`Desktop\挑战杯\AI小学生伴学机器人｜流式交互.docx` 写的是"ESP32 本地离线唤醒（ESP-SR）"。现在板端确实有离线唤醒通道，口径可以对齐；但 Arduino 版（`esp32s3_robot_v3.ino`）仍是云端 ASR 唤醒，别混着讲。
6. **双通道说明**：现在「你好小智」和「小伴」都能唤醒。答辩应主动说明"主唤醒词 + 兼容词"，否则容易被当成 bug。

---

## 7. 回滚

```bat
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\wake_word_detect.h.orig  C:\xz\xiaozhi\main\audio_processing\wake_word_detect.h
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\wake_word_detect.cc.orig C:\xz\xiaozhi\main\audio_processing\wake_word_detect.cc
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\partitions.csv.orig      C:\xz\xiaozhi\partitions.csv
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\sdkconfig.orig           C:\xz\xiaozhi\sdkconfig
cd /d C:\xz\xiaozhi && idf.py fullclean && idf.py build && idf.py -p COM8 flash
```

---

## 8. 交付物清单（`handoff\` 目录）

| 路径 | 内容 | SHA256（前 16 位） |
|---|---|---|
| `handoff-overview.md` | 本文 | — |
| `patches\01-wake_word_detect.h.patch` | 头文件 diff | — |
| `patches\02-wake_word_detect.cc.patch` | 实现 diff（含 TIMEOUT 修复） | — |
| `patches\03-partitions.csv.patch` | 分区表 diff | — |
| `patches\04-sdkconfig.patch` | sdkconfig diff | — |
| `files\wake_word_detect.h` | 改后完整文件 | `f92713890722e368` |
| `files\wake_word_detect.cc` | 改后完整文件 | `a0de95ae6d282b64` |
| `files\partitions.csv` | 改后分区表 | `64ea50d47bd9aee2` |
| `files\srmodels_xiaoban.bin` | 模型包（fst+mn7_cn+wn9，2972389 B）→ `0x10000` | `34fb1762adab154f` |
| `files\xiaozhi_xiaoban.bin` | app（2301408 B）→ `0x310000` | `7cb12a543cf79b86` |
| `files\bootloader.bin` / `partition-table.bin` / `ota_data_initial.bin` | 烧录用 | 见 `files\SHA256SUMS.txt` |
| `logs\serial-verification.md` | 串口实录（含 bug 复现） | — |

相关但不在 `handoff\` 内的资产：
- `Desktop\挑战杯\tools\srmodels_dump.py` —— 模型包逆向解析器（`python tools\srmodels_dump.py <srmodels.bin>`）
- `Desktop\挑战杯\server\wake_match.py` —— 服务端唤醒判定（拼音音节匹配，自测 正例 25/25、负例 23/24）
- `Desktop\挑战杯\wake-word-rework.md` —— 完整分析报告（现状/逆向/四方案/指标）

---

## 9. 给下一个 agent 的建议顺序

1. 先跑 `python tools\srmodels_dump.py handoff\files\srmodels_xiaoban.bin`，确认三模型与 `_MODEL_INFO_`（1 分钟，只读）。
2. 插板子，开 CMD 手动 `idf.py -p COM8 monitor`，让人喊三句，确认 `MultiNet hit: id0=1 ... str=小伴`。
3. 若命中但概率低（`prob < 0.8`）：在 `InitMultiNetWake()` 里加 `mn_iface_->set_det_threshold(mn_data_, 0.85f)`（注意先核对本组件 `set_det_threshold` 的实参个数，`include\esp32s3\esp_mn_iface.h` 里签名是 `(model_iface_data_t*, float)`）。
4. 若误唤醒多：删单字命令 → 只留 4 字词 → 仍多则改 VAD 门控。
5. 若要做"只认小伴"：把 `CONFIG_SR_WN_WN9_NIHAOXIAOZHI_TTS` 换成 `CONFIG_SR_WN_WN9_CUSTOMWORD`（**务必先把定制模型三件套覆盖进 `model\wakenet_model\wn9_customword\`，否则会醒"小爱同学"**）。

---

## 10. 备选路线（未实施）

- **C：官方定制 wn9**（效果最好、改动最小）：乐鑫自定义唤醒词流程训练「小伴」→ 拿 `wn9_index/wn9_data/_MODEL_INFO_` 覆盖 `wn9_customword` → 换一行 sdkconfig → 重编。缺点：排期 1–4 周。
- **D：自训 KWS**（答辩加分）：TTS 合成 + 真实录音 + 加噪混响增强，训 TC-ResNet/DS-CNN → int8 量化 → ESP-DL/TFLite-Micro 部署。工程量大，别在赛前两周动。
