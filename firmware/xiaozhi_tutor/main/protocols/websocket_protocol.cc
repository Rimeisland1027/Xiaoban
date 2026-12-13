#include "websocket_protocol.h"
#include "xiaoban_lan.h"
#include "board.h"
#include "settings.h"
#include "system_info.h"
#include "application.h"

#include <cstring>
#include <cstdint>
#include <ctime>
#include <string>
#include <cJSON.h>
#include <esp_log.h>
#include <mbedtls/md.h>
#include <arpa/inet.h>
#include "assets/lang_config.h"

#define TAG "WS"

namespace {

// The bridge only lends its 8096 device credential to a connection that holds
// the proof secret an operator wrote into NVS. The server checks the same
// message layout (see firmware/xiaozhi_tutor/server/knowledgeVoice.py).
constexpr const char* kKnowledgeProofContext = "xiaoban-kg-v1";
// Reject timestamps from an unset clock instead of shipping a proof the server
// must reject anyway.
constexpr long long kClockFloor = 1700000000;

bool Base64UrlDecode(const std::string& text, std::string* out) {
    auto digit = [](char c) -> int {
        if (c >= 'A' && c <= 'Z') return c - 'A';
        if (c >= 'a' && c <= 'z') return c - 'a' + 26;
        if (c >= '0' && c <= '9') return c - '0' + 52;
        if (c == '-') return 62;
        if (c == '_') return 63;
        return -1;
    };
    out->clear();
    uint32_t buffer = 0;
    int bits = 0;
    for (char c : text) {
        if (c == '=') break;
        int value = digit(c);
        if (value < 0) return false;
        buffer = (buffer << 6) | static_cast<uint32_t>(value);
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out->push_back(static_cast<char>((buffer >> bits) & 0xFF));
        }
    }
    return true;
}

std::string Base64UrlEncode(const unsigned char* data, size_t size) {
    static const char* kTable =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    std::string out;
    out.reserve((size + 2) / 3 * 4);
    for (size_t i = 0; i < size; i += 3) {
        uint32_t chunk = static_cast<uint32_t>(data[i]) << 16;
        if (i + 1 < size) chunk |= static_cast<uint32_t>(data[i + 1]) << 8;
        if (i + 2 < size) chunk |= static_cast<uint32_t>(data[i + 2]);
        out.push_back(kTable[(chunk >> 18) & 0x3F]);
        out.push_back(kTable[(chunk >> 12) & 0x3F]);
        if (i + 1 < size) out.push_back(kTable[(chunk >> 6) & 0x3F]);
        if (i + 2 < size) out.push_back(kTable[chunk & 0x3F]);
    }
    return out;
}

std::string KnowledgeProof(const std::string& secret, const std::string& device_id,
                           const std::string& client_id) {
    long long issued = static_cast<long long>(time(nullptr));
    if (issued < kClockFloor) {
        return "";
    }
    std::string key;
    if (!Base64UrlDecode(secret, &key) || key.empty()) {
        return "";
    }
    std::string message = std::string(kKnowledgeProofContext) + "|" + device_id + "|" +
                          client_id + "|" + std::to_string(issued);
    unsigned char digest[32];
    mbedtls_md_context_t ctx;
    mbedtls_md_init(&ctx);
    const mbedtls_md_info_t* info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    bool ok = info != nullptr && mbedtls_md_setup(&ctx, info, 1) == 0 &&
              mbedtls_md_hmac_starts(&ctx, reinterpret_cast<const unsigned char*>(key.data()),
                                     key.size()) == 0 &&
              mbedtls_md_hmac_update(&ctx,
                                     reinterpret_cast<const unsigned char*>(message.data()),
                                     message.size()) == 0 &&
              mbedtls_md_hmac_finish(&ctx, digest) == 0;
    mbedtls_md_free(&ctx);
    if (!ok) {
        return "";
    }
    return "v1." + std::to_string(issued) + "." + Base64UrlEncode(digest, sizeof(digest));
}

}  // namespace

WebsocketProtocol::WebsocketProtocol() {
    event_group_handle_ = xEventGroupCreate();
}

WebsocketProtocol::~WebsocketProtocol() {
    if (websocket_ != nullptr) {
        delete websocket_;
    }
    vEventGroupDelete(event_group_handle_);
}

void WebsocketProtocol::Start() {
}

void WebsocketProtocol::SendAudio(const std::vector<uint8_t>& data) {
    if (websocket_ == nullptr) {
        return;
    }

    websocket_->Send(data.data(), data.size(), true);
}

void WebsocketProtocol::SendText(const std::string& text) {
    if (websocket_ == nullptr) {
        return;
    }

    if (!websocket_->Send(text)) {
        ESP_LOGE(TAG, "Failed to send text: %s", text.c_str());
        SetError(Lang::Strings::SERVER_ERROR);
    }
}

bool WebsocketProtocol::IsAudioChannelOpened() const {
    return websocket_ != nullptr && websocket_->IsConnected() && !error_occurred_ && !IsTimeout();
}

void WebsocketProtocol::CloseAudioChannel() {
    if (websocket_ != nullptr) {
        delete websocket_;
        websocket_ = nullptr;
    }
}

bool WebsocketProtocol::OpenAudioChannel() {
    if (websocket_ != nullptr) {
        delete websocket_;
    }

    error_occurred_ = false;
    websocket_ = nullptr;
    auto host = xiaoban_lan::Host();
    if (host.empty()) {
        SetError(Lang::Strings::SERVER_NOT_FOUND);
        return false;
    }
    std::string url = "ws://" + host + ":8000/xiaozhi/v1/";
    std::string token = "Bearer " + std::string(CONFIG_WEBSOCKET_ACCESS_TOKEN);
    websocket_ = Board::GetInstance().CreateWebSocket();
    websocket_->SetHeader("Authorization", token.c_str());
    websocket_->SetHeader("Protocol-Version", "1");
    websocket_->SetHeader("Device-Id", SystemInfo::GetMacAddress().c_str());
    websocket_->SetHeader("Client-Id", Board::GetInstance().GetUuid().c_str());

    // Proves this connection holds the operator-issued device proof. The voice
    // bridge refuses to borrow the 8096 device credential without it.
    Settings settings("xiaoban", true);
    std::string proof_secret = settings.GetString("kg_proof", "");
    if (proof_secret.empty()) {
        // Development images may carry the operator-issued secret at build time.
        // Production leaves CONFIG_XIAOBAN_KG_PROOF empty and provisions NVS.
        proof_secret = CONFIG_XIAOBAN_KG_PROOF;
    }
    if (!proof_secret.empty()) {
        std::string proof = KnowledgeProof(proof_secret, SystemInfo::GetMacAddress(),
                                           Board::GetInstance().GetUuid());
        if (proof.empty()) {
            ESP_LOGW(TAG, "Knowledge proof skipped: device clock is not synced");
        } else {
            websocket_->SetHeader("X-Xiaoban-Proof", proof.c_str());
        }
    }

    websocket_->OnData([this](const char* data, size_t len, bool binary) {
        if (binary) {
            if (on_incoming_audio_ != nullptr) {
                on_incoming_audio_(std::vector<uint8_t>((uint8_t*)data, (uint8_t*)data + len));
            }
        } else {
            // Parse JSON data
            auto root = cJSON_Parse(data);
            auto type = cJSON_GetObjectItem(root, "type");
            if (type != NULL) {
                if (strcmp(type->valuestring, "hello") == 0) {
                    ParseServerHello(root);
                } else {
                    if (on_incoming_json_ != nullptr) {
                        on_incoming_json_(root);
                    }
                }
            } else {
                ESP_LOGE(TAG, "Missing message type, data: %s", data);
            }
            cJSON_Delete(root);
        }
        last_incoming_time_ = std::chrono::steady_clock::now();
    });

    websocket_->OnDisconnected([this]() {
        ESP_LOGI(TAG, "Websocket disconnected");
        if (on_audio_channel_closed_ != nullptr) {
            on_audio_channel_closed_();
        }
    });

    if (!websocket_->Connect(url.c_str())) {
        xiaoban_lan::Reset();
        ESP_LOGE(TAG, "Failed to connect to websocket server");
        SetError(Lang::Strings::SERVER_NOT_FOUND);
        return false;
    }

    // Send hello message to describe the client
    // keys: message type, version, audio_params (format, sample_rate, channels)
    std::string message = "{";
    message += "\"type\":\"hello\",";
    message += "\"version\": 1,";
    message += "\"transport\":\"websocket\",";
    if constexpr (kTtsLocalDrainEnabled) {
        message += "\"features\":{\"tts_local_drain\":true},";
    }
    message += "\"audio_params\":{";
    message += "\"format\":\"opus\", \"sample_rate\":16000, \"channels\":1, \"frame_duration\":" + std::to_string(OPUS_FRAME_DURATION_MS);
    message += "}}";
    websocket_->Send(message);

    // Wait for server hello
    EventBits_t bits = xEventGroupWaitBits(event_group_handle_, WEBSOCKET_PROTOCOL_SERVER_HELLO_EVENT, pdTRUE, pdFALSE, pdMS_TO_TICKS(10000));
    if (!(bits & WEBSOCKET_PROTOCOL_SERVER_HELLO_EVENT)) {
        ESP_LOGE(TAG, "Failed to receive server hello");
        SetError(Lang::Strings::SERVER_TIMEOUT);
        return false;
    }

    if (on_audio_channel_opened_ != nullptr) {
        on_audio_channel_opened_();
    }

    return true;
}

void WebsocketProtocol::ParseServerHello(const cJSON* root) {
    auto transport = cJSON_GetObjectItem(root, "transport");
    if (transport == nullptr || strcmp(transport->valuestring, "websocket") != 0) {
        ESP_LOGE(TAG, "Unsupported transport: %s", transport->valuestring);
        return;
    }

    auto audio_params = cJSON_GetObjectItem(root, "audio_params");
    if (audio_params != NULL) {
        auto sample_rate = cJSON_GetObjectItem(audio_params, "sample_rate");
        if (sample_rate != NULL) {
            server_sample_rate_ = sample_rate->valueint;
        }
    }

    xEventGroupSetBits(event_group_handle_, WEBSOCKET_PROTOCOL_SERVER_HELLO_EVENT);
}
