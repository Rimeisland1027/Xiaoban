# xiaozhi + 「小伴」唤醒（MultiNet 通道）补丁说明

来源：`C:\xz\xiaozhi`（本机已编译通过，`BUILD_EXIT=0`）。原件备份在 `C:\xz\xiaozhi\wake_xiaoban_backup\`。

## 补丁构成

| 文件 | 放回位置 | 作用 |
|---|---|---|
| `wake_word_detect.h` | `main/audio_processing/` | 引入 ESP-SR MultiNet 头文件，加成员与方法声明 |
| `wake_word_detect.cc` | `main/audio_processing/` | 初始化 `mn7_cn`、加命令词「小伴/小伴小伴/你好小伴」、在检测任务里流式识别并复用原唤醒回调 |
| `partitions.csv` | 工程根目录 | `model` 分区 0xF0000 → 0x300000，app 分区后移（新模型包含 mn7_cn，共 2.96 MB） |
| `srmodels_xiaoban.bin` | 烧到 `0x10000`（或由 `idf.py flash` 自动打包） | `fst + mn7_cn + wn9_nihaoxiaozhi_tts` 模型包 |

## 应用到任意一份 xiaozhi-esp32 工程

```bat
copy /Y wake_word_detect.h  main\audio_processing\
copy /Y wake_word_detect.cc main\audio_processing\
copy /Y partitions.csv      .

:: sdkconfig（或用 idf.py menuconfig）
::   CONFIG_USE_MULTINET=y
::   CONFIG_SR_MN_CN_MULTINET7_QUANT=y
::   CONFIG_SR_WN_WN9_NIHAOXIAOZHI_TTS=y      （保留为备用唤醒词）

call %IDF_PATH%\export.bat
idf.py build
idf.py -p COM8 flash
idf.py -p COM8 monitor
```

## 串口验收关键字

```
WakeWordDetect: MultiNet wake ready: model=mn7_cn chunk=<N>
WakeWordDetect: MultiNet hit: id0=1 prob=... str=xiao ban
WakeWordDetect: Wake word detected (multinet): 小伴
```

## 行为说明

- 双通道：WakeNet「你好小智」+ MultiNet「小伴」都能唤醒，命中后走同一条 `OnWakeWordDetected` → 连服务器 → 上送唤醒音频。
- 1.5 s 防抖，避免一次说话重复唤醒。
- 若 `model` 分区里没有 `mn7_cn`（例如只 OTA 了 app 没烧模型），`InitMultiNetWake()` 会打印错误并**自动退化为只剩 WakeNet**，不会崩。
- 运行时换词使用拼音音节，例如 `wake_word_detect_.AddCustomWakeWords({"xiao ban", "xiao ban tong xue"})`。只把 DETECTED 且有候选词的帧计为命中，TIMEOUT 时清理识别器。

## 回滚

```bat
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\wake_word_detect.h.orig  main\audio_processing\wake_word_detect.h
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\wake_word_detect.cc.orig main\audio_processing\wake_word_detect.cc
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\partitions.csv.orig      partitions.csv
copy /Y C:\xz\xiaozhi\wake_xiaoban_backup\sdkconfig.orig           sdkconfig
idf.py fullclean && idf.py build && idf.py -p COM8 flash
```

## 已知取舍

- 「小伴」两字音节少，常开流式识别的误唤醒率高于 4 字唤醒词。现场优先用「小伴小伴」/「你好小伴」；嫌吵就删掉单字命令。
- `mn7_cn` 常开占用 PSRAM 与 CPU。需要省资源时，在 `AudioDetectionTask()` 里给 `DetectMultiNetWake` 加 `res->vad_state == AFE_VAD_SPEECH` 条件。
