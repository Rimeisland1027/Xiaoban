# 「小伴」唤醒词改造：项目现状 + 逆向结论 + 落地方案

> 生成时间：2026-11-22　｜　工作目录：`C:\Users\Administrator\Desktop\挑战杯`
> 实物固件工作副本：`C:\xz\xiaozhi`（ESP-IDF 5.4.1，已在本机编译通过）

---

## 一、现状盘点（以代码/构建产物为准）

### 1.1 仓库里其实有**两套**机器人实现

| 实现 | 路径 | 唤醒方式 | 现状 |
|---|---|---|---|
| Arduino 自研（v1/v2/v3） | `esp32s3_robot_v3\esp32s3_robot_v3.ino` | **云端 ASR 关键词**：待机录音 → `POST /bi/wakecheck` → 服务端 Paraformer 转文字 → 关键词匹配 | 可用，但一次唤醒要"说完一整句 + 上传 + 识别" |
| 小智开源固件 | `xiaozhi-src\...`（源码）／`C:\xz\xiaozhi`（实际编译烧录的工作副本） | **板端 ESP-SR WakeNet 离线唤醒** | 已编译并烧录，唤醒词是**「你好小智」** |

`C:\esp\*.log` 时间线显示：今天 17:31–18:28 完成 ESP-IDF 安装 → `idf.py build` → `flash`（`flash4.log` rc=0），最后一次构建产物 `xiaozhi.bin = 0x21c980`。也就是说**板子现在跑的是"你好小智"**，这就是"唤醒词要改成小伴"的真实痛点。

### 1.2 服务端（v3 链路）

`server\bi_service_v3.py`：

- `WAKE_WORDS`（183–189 行）已经写满「小伴/小半/小宝/小办/小瓣/小班/手办/伴伴…」，`is_wake()`（192–202 行）是**纯字符串包含 + ≤4 字含"伴"兜底**。
- 端点：`POST /wakecheck`、`POST /ask`、`GET /tts`、`GET /frame.bin`。
- 也就是说：**文字层面早就叫小伴了**，改不动的是"板端离线唤醒"这一层。

### 1.3 与申报书口径的差距（评审会被问）

`AI小学生伴学机器人｜流式交互.docx` 的"硬件分工 / 上电初始化"明确写：

> ESP32 边缘端：…**本地离线唤醒监听**；阶段1：待机唤醒（**ESP32 本地完成，不上云**）

`AI伴学小机器人-项目审核意见.docx` 也把"端侧离线唤醒词"列为**断网兜底三件套之首**。

而 `esp32s3_robot_v3.ino`（1333–1379 行）实际是"录音→上传→云端判定"。**申报书承诺离线、固件实为云端** —— 这个洞今天必须补，否则一问就露。

---

## 二、逆向：ESP-SR 的"唤醒词"到底存在哪

对象：`C:\xz\xiaozhi\build\srmodels\srmodels.bin`（烧到 `model` 分区，`0x10000`）。

### 2.1 包格式（来自 `esp-sr/model/pack_model.py` 文档 + 实测吻合）

```
model_pack_t {
    int32  model_num;
    model_info_t info[model_num];      // 36 + 40*files 字节
    // 之后依次是各成员文件原始字节
}
model_info_t {
    char model_name[32];
    int32 file_number;
    { char file_name[32]; int32 start; int32 len; } files[file_number];
}
```

实测：`291042 = 4 + (36+40*3) + 289638 + 1200 + 44`，完全对得上。

### 2.2 用工具把模型包读出来（已交付并跑通）

```powershell
python tools\srmodels_dump.py C:\xz\xiaozhi\build\srmodels\srmodels.bin
```

改动前的输出：

```
=== model #1: wn9_nihaoxiaozhi_tts ===
    wn9_data     off=0xA0      len=289638
    wn9_index    off=0x46C06   len=1200
    _MODEL_INFO_ off=0x470B6   len=44
    _MODEL_INFO_ : 'wakenet9l_tts1h8_你好小智_3_0.631_0.635'
    -> 上报唤醒词: 你好小智
```

### 2.3 关键结论（三条，全部有代码依据）

1. **唤醒词字符串只是标签，不是"配置"。**
   `esp-sr/src/model_path.c: get_wake_words_from_info()` 把 `_MODEL_INFO_` 按 `_` 切分，取第 3、7、11…（`i % 4 == 3`）个 token 当唤醒词。所以把 `_MODEL_INFO_` 里的"你好小智"改成"小伴"，**只会让串口日志/上报文本显示"小伴"，模型照样只对"你好小智"的声学特征出分**。改字不能改音。

2. **换词的唯一"正规"路径是换 `wn9_data/wn9_index` 这两个量化权重文件。**
   模型选择发生在编译期：`sdkconfig` 里 `CONFIG_SR_WN_WN9_*` → `esp-sr/model/movemodel.py` 按名字把 `model/wakenet_model/<name>` 拷进 `build/srmodels/` → `pack_model.py` 打包 → 烧 `model` 分区。
   运行时 `main/audio_processing/wake_word_detect.cc:38-51` 用 `esp_srmodel_init("model")` 扫描分区、按 `wn9` 前缀挑模型，并按打包顺序**取最后一个**。

3. **官方确实留了一个"自定义唤醒词"槽位。**
   `model/wakenet_model/wn9_customword/` 存在，但里面的内容是占位模型：

   ```
   _MODEL_INFO_ = 'WakeNet9_v1h24_小爱同学_3_0.620_0.627'
   ```

   也就是说：`CONFIG_SR_WN_WN9_CUSTOMWORD=y` 只是"把 wn9_customword 这个目录打包进去"，**目录里放谁的模型，就唤醒什么词**。把乐鑫定制训练好的 `wn9_index / wn9_data / _MODEL_INFO_` 三件套覆盖进去即可，不用改一行代码。

### 2.4 顺带发现的第二条离线通道：MultiNet（中文命令词，任意词免训练）

`managed_components/espressif__esp-sr` 里已经带了完整的中文多命令词模型：`mn7_cn`（2.66 MB）、`mn6_cn`（3.68 MB）、`fst`（命令词 FST）。

API（`src/include/esp_mn_speech_commands.h`）：

```c
esp_mn_commands_add(int command_id, const char *string);   // 直接塞汉字，内部转拼音建 FST
esp_mn_commands_update();                                  // 返回无法切词的短语
```

**这就是"不改模型也能在板子上唤醒小伴"的现实途径**：命令词是拼音序列匹配，所以"小伴"这种任意词都能加，不需要训练、不需要等乐鑫排期。

---

## 三、四条路线对比

| # | 方案 | 唤醒词=小伴 | 离线 | 需要训练/排期 | 改动量 | 风险 |
|---|---|---|---|---|---|---|
| A | 服务端 ASR 关键词（现状，升级为拼音音节匹配） | 是（识别层面） | 否 | 无 | 小 | 延迟 0.8–1.5 s，断网即哑 |
| **B** | **板端 MultiNet 自定义命令词（已实装）** | **是** | **是** | **无** | 中（改 1 个 .h/.cc + 分区表） | 短词误唤醒率偏高，RAM/CPU 上升 |
| C | 官方定制 wn9 模型，塞进 `wn9_customword` 槽位 | 是 | 是 | **要**（定制训练 1–4 周） | 极小（换 3 个文件 + 1 行 sdkconfig） | 排期不可控 |
| D | 自训 KWS（TC-ResNet/DS-CNN + TTS 语料增强，ESP-DL 部署） | 是 | 是 | 要（自训 1–2 周） | 大 | 工程量大，答辩是加分项不是保底 |

推荐组合：**B 现在就上（双通道：小伴 + 你好小智备份）＋ A 作为长句兜底＋ C 同步提申请**。D 写进"后续工作"。

---

## 四、已落地：方案 B（板端 MultiNet 唤醒"小伴"）

### 4.1 改了哪些文件（工作副本 `C:\xz\xiaozhi`，原件已备份到 `wake_xiaoban_backup\`）

1. `main/audio_processing/wake_word_detect.h`
   增加 `esp_mn_iface.h / esp_mn_models.h / esp_mn_speech_commands.h` 引入，
   成员 `mn_iface_ / mn_data_ / mn_chunk_ / mn_input_ / mn_last_hit_us_`，
   接口 `InitMultiNetWake()`、`DetectMultiNetWake()`、`AddCustomWakeWords()`。

2. `main/audio_processing/wake_word_detect.cc`
   - `Initialize()` 里 AFE 建好之后调 `InitMultiNetWake()`；
   - `mn7_cn` 建实例（`duration=6000ms`），`esp_mn_commands_add` 加三条：
     `小伴` / `小伴小伴` / `你好小伴`，`esp_mn_commands_update()`；
   - `AudioDetectionTask()` 里把 AFE fetch 出来的 16k 单声道音频按
     `get_samp_chunksize()` 攒块喂 `detect()`，命中就
     `StopDetection() → last_detected_wake_word_="小伴" → 回调`（复用原有唤醒后续流程，一路到 `SendWakeWordDetected`）；
   - 1.5 s 防抖，避免一次说话触发多次。

3. `partitions.csv`：`model` 分区从 `0xF0000` 扩到 `0x300000`，app 分区后移
   （实测新 `srmodels.bin = 0x2D5AE5`，2.96 MB，装得下）：

   ```
   model, data, spiffs, 0x10000,  0x300000,
   ota_0, app,  ota_0,  0x310000, 6M,
   ota_1, app,  ota_1,  0x910000, 6M,
   ```

4. `sdkconfig`：

   ```
   CONFIG_USE_MULTINET=y
   CONFIG_SR_MN_CN_MULTINET7_QUANT=y
   ```

### 4.2 编译结果（本机真实执行）

```
xiaozhi.bin binary size 0x231dc0 bytes. Smallest app partition is 0x600000 bytes.
Project build complete.
0x10000  build\srmodels\srmodels.bin
0x310000 build\xiaozhi.bin
BUILD_EXIT=0
```

新模型包内容（`tools\srmodels_dump.py` 验证）：

```
model_num=3
  fst                 commands_cn.txt / commands_en.txt
  mn7_cn              mn7_data(2659972) / mn7_index / vocab / _MODEL_INFO_
  wn9_nihaoxiaozhi_tts  wn9_data / wn9_index / 'wakenet9l_tts1h8_你好小智_3_0.631_0.635'
```

### 4.3 上板步骤

```bat
:: 1) 线插板子，确认串口（脚本里默认 COM8）
:: 2) 烧写（必须整片，因为分区表变了）
cd /d C:\xz\xiaozhi
call C:\esp\esp-idf\export.bat
idf.py -p COM8 flash
idf.py -p COM8 monitor
```

> 分区表变了，**不要 OTA/局部烧**，直接 `idf.py flash` 全量（`erase_flash` 更保险）。
> 想看唤醒是否由 MultiNet 触发，串口里找这两行：
> `WakeWordDetect: MultiNet wake ready: model=mn7_cn chunk=...`
> `WakeWordDetect: MultiNet hit: state=1 num=1 id0=1 str=小伴`
> `WakeWordDetect: Wake word detected (multinet): 小伴`

### 4.4 调参与风险

- **误唤醒**：两字词天然容易误触。现在三条命令词一起用，`小伴小伴`/`你好小伴` 更稳；如果现场误唤醒多，先删掉单字命令 `小伴` 只留两条长词。
- **CPU/RAM**：`mn7_cn` 常开流式识别，ESP32-S3 N16R8 + 8 MB PSRAM 可跑；若卡顿，把 `DetectMultiNetWake` 的调用加上 `res->vad_state == AFE_VAD_SPEECH` 判断（只在检测到人声时跑）。
- **双通道**：WakeNet「你好小智」仍在，属于**备用唤醒词**，演示时可以说"主唤醒词小伴，兼容词你好小智"，反而显得稳。
- **回滚**：`C:\xz\xiaozhi\wake_xiaoban_backup\` 四个 `.orig` 覆盖回去 + `idf.py build` 即可。

---

## 五、已落地：方案 A（服务端唤醒判定升级）

新文件 `server\wake_match.py`，可直接替换 `bi_service_v3.py` 里的 `is_wake()`：

```python
from wake_match import is_wake          # 放到 bi_service_v3.py 同级目录
...
wake, why = is_wake(text)
sys.stderr.write('wake=%d why=%s text=%r\n' % (wake, why, text))
```

判定分三层：

1. 字面词表（沿用 v3 的 `WAKE_WORDS`，含"手办/笑伴/晓伴"这类 ASR 偏差）；
2. **拼音音节层**：`xiao` + `ban` 家族（`ban/bang/bao/ben/bian/bai`），允许中间夹语气词（啊/呀/呢/吧/喂）、允许重复（小伴小伴）——`小伴儿啊`、`喂小伴`、`小 伴`、`小班` 都能过；
3. 短句兜底收紧为"≤3 字、末音节在 ban 家族、首音节像称呼"，把 `伴读/伴郎/班级/白板/半糖` 这类老规则误唤醒挡掉。

自测（`python server\wake_match.py --selftest`，本机实跑）：

```
backend      : pypinyin
正例 命中    : 25/25
负例 正确拒绝: 23/24      # 唯一误唤醒"小班同学"，因为词表里本来就有"小班"
```

服务端装依赖：`pip install pypinyin`（没有时会自动退化成内置的 xiao/ban 同音字表，不崩）。

---

## 六、方案 C：官方定制 wn9（"最省事、最像原厂"的一条）

1. 走乐鑫 ESP-SR 自定义唤醒词流程（`ESP_Wake_Words_Customization`，或 issue #88 的"TTS 样本训练"法），目标词填 **小伴**（建议训练"小伴小伴"两遍词，抗误唤醒更好）。
2. 拿到 `wn9_index` / `wn9_data` / `_MODEL_INFO_` 三件套后：

   ```powershell
   $d='C:\xz\xiaozhi\managed_components\espressif__esp-sr\model\wakenet_model\wn9_customword'
   Copy-Item 新模型\wn9_index,$d -Force
   Copy-Item 新模型\wn9_data,$d -Force
   Copy-Item 新模型\_MODEL_INFO_,$d -Force
   ```

3. `sdkconfig`：关掉 `CONFIG_SR_WN_WN9_NIHAOXIAOZHI_TTS`，打开 `CONFIG_SR_WN_WN9_CUSTOMWORD=y`。
4. `idf.py build && idf.py -p COM8 flash`。
5. 校验：`python tools\srmodels_dump.py build\srmodels\srmodels.bin` 应看到模型名 `wn9_customword`、`_MODEL_INFO_` 里第 3 个 token 是"小伴"。

> 注意：`wn9_customword` 目录里现在装的是"小爱同学"占位模型，**先换文件再开这个开关**，否则醒过来的是"小爱同学"。

---

## 七、上板验证与可量化指标（答辩用）

| 指标 | 怎么测 | 目标 |
|---|---|---|
| 唤醒率 | 3 人 × 每人 20 次（正常/稍快/远 2 m），记成功次数 | ≥ 90% |
| 误唤醒 | 连续播放 30 min 课堂录音/电视声，记误触发 | ≤ 1 次/小时 |
| 唤醒延迟 | 串口打点：说话结束 → `>> WAKE`，或数毫秒时间戳 | 板端方案 < 300 ms；云端方案 0.8–1.5 s |
| 断网可用性 | 拔路由，喊小伴 | 板端方案仍能唤醒（表情/提示音），云端方案必然失效 |

建议在 `wake_word_detect.cc` 命中分支加一行 `ESP_LOGI(TAG, "wake at %lld ms", esp_timer_get_time()/1000);`，配合手机拍秒表即可出数。

---

## 八、答辩口径（建议直接抄）

> 唤醒采用**双通道**：板端 ESP-SR MultiNet 中文命令词做**离线自定义唤醒**（唤醒词"小伴"，不需要训练、可现场改词），WakeNet 的"你好小智"作为兼容备用词；云端 ASR 再做一层**音节级复核**（xiao+ban 同音容错）兜住口音和远场。
> 这样断网也能唤醒、联网识别更准，和"纯云端唤醒"的常见方案相比，响应快一个数量级。

---

## 九、交付物清单

| 文件 | 说明 |
|---|---|
| `tools\srmodels_dump.py` | ESP-SR 模型包逆向解析（列出模型、成员文件偏移、`_MODEL_INFO_`、还原唤醒词），已在本机跑通 |
| `server\wake_match.py` | 服务端「小伴」唤醒判定（字面 + 拼音音节 + 收紧兜底），带自测集 |
| `firmware\xiaozhi_wake_xiaoban\wake_word_detect.h/.cc` | 已编译通过的 MultiNet 唤醒补丁 |
| `firmware\xiaozhi_wake_xiaoban\partitions.csv` | 扩容后的分区表（model 3 MB） |
| `firmware\xiaozhi_wake_xiaoban\srmodels_xiaoban.bin` | 打好包的模型镜像（fst + mn7_cn + wn9，2.96 MB），可直接烧 `0x10000` |
| `C:\esp\build_xiaoban.log` | 本次构建日志（`BUILD_EXIT=0`） |
