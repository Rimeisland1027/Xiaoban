#ifndef WAKE_WORD_DETECT_H
#define WAKE_WORD_DETECT_H

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/event_groups.h>

#include <esp_afe_sr_models.h>
#include <esp_nsn_models.h>

/* 小伴：自定义唤醒词通道。
 * WakeNet 的唤醒词固化在量化模型权重里（wn9_*），只能靠“官方定制训练”换词；
 * 这里用 ESP-SR 的 MultiNet（中文命令词用空格分隔的拼音注册）做第二条唤醒通道，
 * 任意词都能用、不需要训练，代价是更多 RAM/CPU。
 * 只要 sdkconfig 里选中了中文 MultiNet 模型，这段就参与编译。 */
#if defined(CONFIG_SR_MN_CN_MULTINET7_QUANT) || defined(CONFIG_SR_MN_CN_MULTINET6_QUANT)
#include <esp_mn_iface.h>
#include <esp_mn_models.h>
#include <esp_mn_speech_commands.h>
#define XIAOBAN_MN_WAKE 1
#endif

#include <list>
#include <string>
#include <vector>
#include <functional>
#include <mutex>
#include <condition_variable>


class WakeWordDetect {
public:
    WakeWordDetect();
    ~WakeWordDetect();

    void Initialize(int channels, bool reference);
    void Feed(const std::vector<int16_t>& data);
    void OnWakeWordDetected(std::function<void(const std::string& wake_word)> callback);
    void OnVadStateChange(std::function<void(bool speaking)> callback);
    void StartDetection();
    void StopDetection();
    bool IsDetectionRunning();
    void EncodeWakeWordData();
    bool GetWakeWordOpus(std::vector<uint8_t>& opus);
    const std::string& GetLastDetectedWakeWord() const { return last_detected_wake_word_; }

private:
    esp_afe_sr_data_t* afe_detection_data_ = nullptr;
    char* wakenet_model_ = NULL;
    std::vector<std::string> wake_words_;
    std::vector<int16_t> input_buffer_;
    EventGroupHandle_t event_group_;
    std::function<void(const std::string& wake_word)> wake_word_detected_callback_;
    std::function<void(bool speaking)> vad_state_change_callback_;
    bool is_speaking_ = false;
    int channels_;
    bool reference_;
    std::string last_detected_wake_word_;

    TaskHandle_t wake_word_encode_task_ = nullptr;
    StaticTask_t wake_word_encode_task_buffer_;
    StackType_t* wake_word_encode_task_stack_ = nullptr;
    std::list<std::vector<int16_t>> wake_word_pcm_;
    std::list<std::vector<uint8_t>> wake_word_opus_;
    std::mutex wake_word_mutex_;
    std::condition_variable wake_word_cv_;

    void StoreWakeWordData(uint16_t* data, size_t size);
    void AudioDetectionTask();

#ifdef XIAOBAN_MN_WAKE
public:
    /* 运行时替换自定义唤醒词（拼音音节），返回被模型拒绝的短语数 */
    int AddCustomWakeWords(const std::vector<std::string>& words);

private:
    esp_mn_iface_t* mn_iface_ = nullptr;
    model_iface_data_t* mn_data_ = nullptr;
    int mn_chunk_ = 0;                 // MultiNet 每次需要的样本数（16k, int16）
    std::vector<int16_t> mn_input_;    // 攒够一个 chunk 再送模型
    int64_t mn_last_hit_us_ = 0;       // 防抖：1.5s 内不重复触发
    void InitMultiNetWake();
    bool DetectMultiNetWake(const int16_t* data, size_t samples);
#endif
};

#endif
