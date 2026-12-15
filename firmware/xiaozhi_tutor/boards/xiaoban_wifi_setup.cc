#include "xiaoban_wifi_setup.h"

#include <algorithm>
#include <cctype>
#include <cstring>
#include <span>
#include <string>
#include <vector>

#include <esp_event.h>
#include <esp_log.h>
#include <esp_lvgl_port.h>
#include <esp_netif.h>
#include <esp_system.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/event_groups.h>
#include <freertos/queue.h>
#include <mbedtls/platform_util.h>
#include <nvs.h>
#include <ssid_manager.h>

#include "xiaoban_display.h"
#include "xiaoban_modal.h"

namespace {
using XiaobanModal::Button;
using XiaobanModal::Label;

enum class Action { Scan, Connect, Back };
struct Command {
    char ssid[33];
    char password[65];
    uint8_t bssid[6];
    uint8_t channel;
    wifi_auth_mode_t auth;

    void ClearPassword() {
        mbedtls_platform_zeroize(password, sizeof(password));
    }
};

constexpr EventBits_t kAddress = BIT0;
constexpr EventBits_t kDisconnected = BIT1;

bool Supported(wifi_auth_mode_t auth) {
    switch (auth) {
        case WIFI_AUTH_OPEN:
        case WIFI_AUTH_WPA_PSK:
        case WIFI_AUTH_WPA2_PSK:
        case WIFI_AUTH_WPA_WPA2_PSK:
        case WIFI_AUTH_WPA3_PSK:
        case WIFI_AUTH_WPA2_WPA3_PSK:
            return true;
        default:
            return false;
    }
}

void WifiStopped(void* data, esp_event_base_t, int32_t, void*) {
    xEventGroupSetBits(static_cast<EventGroupHandle_t>(data), kDisconnected);
}

void GotAddress(void* data, esp_event_base_t, int32_t, void*) {
    xEventGroupSetBits(static_cast<EventGroupHandle_t>(data), kAddress);
}

enum class Connection { Connected, Rejected, TimedOut };

Connection Connect(const Command& cmd, EventGroupHandle_t events) {
    wifi_config_t config{};
    memcpy(config.sta.ssid, cmd.ssid, strlen(cmd.ssid));
    memcpy(config.sta.password, cmd.password, strlen(cmd.password));
    memcpy(config.sta.bssid, cmd.bssid, sizeof(cmd.bssid));
    config.sta.bssid_set = true;
    config.sta.channel = cmd.channel;
    config.sta.threshold.authmode = cmd.auth == WIFI_AUTH_OPEN ? WIFI_AUTH_OPEN : WIFI_AUTH_WPA_PSK;
    config.sta.pmf_cfg.capable = true;
    config.sta.sae_pwe_h2e = WPA3_SAE_PWE_BOTH;

    xEventGroupClearBits(events, kAddress | kDisconnected);
    const auto configured = esp_wifi_set_config(WIFI_IF_STA, &config);
    mbedtls_platform_zeroize(config.sta.password, sizeof(config.sta.password));
    if (configured != ESP_OK || esp_wifi_connect() != ESP_OK) {
        return Connection::Rejected;
    }
    const auto result = xEventGroupWaitBits(events, kAddress | kDisconnected, pdTRUE,
                                           pdFALSE, pdMS_TO_TICKS(16000));
    if (result & kAddress) {
        return Connection::Connected;
    }
    if (result & kDisconnected) {
        return Connection::Rejected;
    }
    esp_wifi_disconnect();
    xEventGroupWaitBits(events, kDisconnected, pdTRUE, pdFALSE, pdMS_TO_TICKS(1000));
    return Connection::TimedOut;
}

class SetupScreen {
public:
    SetupScreen(XiaobanDisplay* display, QueueHandle_t queue, Command& command)
        : display_(display), queue_(queue), command_(command), saved_(XiaobanWifiSetup::HasSavedNetwork()) {}

    void Busy(const char* text) {
        auto* parent = display_->CreateModal();
        Label(parent, "Wi-Fi 配网", 68, 49, 224, true);
        Label(parent, text, 40, 133, 280);
    }

    void Networks(std::vector<wifi_ap_record_t> networks, bool success, const char* message = nullptr) {
        networks_ = std::move(networks);
        auto* parent = display_->CreateModal();
        Label(parent, "选择 Wi-Fi", 60, 46, 240, true);
        Label(parent, message ? message : !success ? "扫描失败，请重试" :
              networks_.empty() ? "没有找到可连接的网络" : "选择附近的 2.4 GHz 网络", 42, 79, 276);
        auto* list = lv_obj_create(parent);
        lv_obj_remove_style_all(list);
        // The touch sensor covers less than the visible circle, including at the bottom.
        lv_obj_set_pos(list, 68, 104);
        lv_obj_set_size(list, 224, 156);
        lv_obj_set_layout(list, LV_LAYOUT_FLEX);
        lv_obj_set_flex_flow(list, LV_FLEX_FLOW_COLUMN);
        lv_obj_set_style_pad_row(list, 5, 0);
        lv_obj_set_scroll_dir(list, LV_DIR_VER);
        lv_obj_set_scrollbar_mode(list, LV_SCROLLBAR_MODE_AUTO);
        for (auto& ap : networks_) {
            std::string name(reinterpret_cast<const char*>(ap.ssid));
            name += ap.authmode == WIFI_AUTH_OPEN ? "  (开放)" : "";
            auto* button = Button(list, name.c_str(), 0, 0, 216, 38, [](lv_event_t* e) {
                auto* self = Self(e);
                const auto index = lv_obj_get_index(lv_event_get_current_target_obj(e));
                self->selected_ = self->networks_.at(index);
                self->uppercase_ = self->numeric_ = false;
                if (self->selected_.authmode == WIFI_AUTH_OPEN) {
                    self->Send(Action::Connect);
                } else {
                    self->Password();
                }
            }, this);
            auto* label = lv_obj_get_child(button, 0);
            lv_obj_set_style_text_font(label, &font_puhui_16_4, 0);
            lv_obj_set_width(label, 202);
            lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
            lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
        }
        Button(parent, "重新扫描", saved_ ? 104 : 125, 264, saved_ ? 88 : 110, 32, [](lv_event_t* e) {
            Self(e)->Send(Action::Scan);
        }, this, true);
        if (saved_) {
            Button(parent, "返回", 196, 264, 60, 32, [](lv_event_t* e) {
                Self(e)->Send(Action::Back);
            }, this);
        }
    }

    void Retry(Connection result) {
        const char* error = result == Connection::Rejected
            ? "连接失败，请重试" : "连接超时，请重试";
        if (selected_.authmode == WIFI_AUTH_OPEN) {
            Networks(std::move(networks_), true, error);
            return;
        }
        Password(error, command_.password);
        command_.ClearPassword();
    }

private:
    static SetupScreen* Self(lv_event_t* event) {
        return static_cast<SetupScreen*>(lv_event_get_user_data(event));
    }

    void Send(Action action) {
        // Only the action crosses the queue. Busy() removes the form before LVGL
        // unlocks, so the worker owns the single command until it restores the UI.
        if (action == Action::Connect) {
            memcpy(command_.ssid, selected_.ssid, sizeof(command_.ssid));
            memcpy(command_.bssid, selected_.bssid, sizeof(command_.bssid));
            command_.channel = selected_.primary;
            command_.auth = selected_.authmode;
            if (command_.auth != WIFI_AUTH_OPEN) {
                const char* value = lv_textarea_get_text(input_);
                const size_t length = strlen(value);
                if (length < 8 || length > 64 || (length == 64 &&
                    !std::all_of(value, value + length, [](unsigned char c) { return std::isxdigit(c); }))) {
                    lv_label_set_text(status_, "检查密码长度或格式");
                    return;
                }
                memcpy(command_.password, value, length + 1);
            }
        }
        if (xQueueSend(queue_, &action, 0) == pdTRUE) {
            if (action == Action::Connect && selected_.authmode != WIFI_AUTH_OPEN) {
                lv_textarea_set_text(input_, "");
            }
            Busy(action == Action::Connect ? "正在连接…" : action == Action::Scan ? "正在扫描…" : "正在返回…");
        } else {
            command_.ClearPassword();
        }
    }

    void Password(const char* message = "", const char* retry_password = nullptr) {
        auto* parent = display_->CreateModal();
        auto* title = Label(parent, reinterpret_cast<const char*>(selected_.ssid), 130, 70, 100, true);
        lv_label_set_long_mode(title, LV_LABEL_LONG_DOT);
        auto* back = Button(parent, LV_SYMBOL_LEFT, 96, 69, 32, 27, [](lv_event_t* e) {
            auto* self = Self(e);
            lv_textarea_set_text(self->input_, "");
            self->Networks(std::move(self->networks_), true);
        }, this);
        auto* connect = Button(parent, LV_SYMBOL_RIGHT, 232, 69, 32, 27, [](lv_event_t* e) {
            Self(e)->Send(Action::Connect);
        }, this, true);
        for (auto* action : {back, connect}) {
            lv_obj_set_style_radius(action, LV_RADIUS_CIRCLE, 0);
            lv_obj_set_style_text_font(lv_obj_get_child(action, 0), LV_FONT_DEFAULT, 0);
        }
        input_ = lv_textarea_create(parent);
        lv_obj_set_pos(input_, 77, 97);
        lv_obj_set_size(input_, 158, 28);
        lv_obj_set_style_pad_ver(input_, 5, 0);
        lv_obj_set_style_text_font(input_, &font_puhui_16_4, LV_PART_TEXTAREA_PLACEHOLDER);
        lv_textarea_set_one_line(input_, true);
        lv_textarea_set_placeholder_text(input_, "输入 Wi-Fi 密码");
        lv_textarea_set_password_mode(input_, true);
        lv_textarea_set_password_show_time(input_, 0);
        lv_textarea_set_max_length(input_, 64);
        if (retry_password) {
            // Restore only for this AP, masked even if the old form was showing it.
            lv_textarea_set_text(input_, retry_password);
            lv_textarea_set_cursor_pos(input_, LV_TEXTAREA_CURSOR_LAST);
        }
        Button(parent, "显示", 239, 97, 44, 28, [](lv_event_t* e) {
            auto* self = Self(e);
            const bool hide = !lv_textarea_get_password_mode(self->input_);
            lv_textarea_set_password_mode(self->input_, hide);
            lv_label_set_text(lv_obj_get_child(lv_event_get_current_target_obj(e), 0), hide ? "显示" : "隐藏");
        }, this);
        status_ = Label(parent, message, 105, 43, 150);
        lv_obj_set_style_text_color(status_, lv_color_hex(0x7D4839), 0);
        lv_label_set_long_mode(status_, LV_LABEL_LONG_DOT);
        keypad_ = lv_obj_create(parent);
        lv_obj_remove_style_all(keypad_);
        lv_obj_set_pos(keypad_, 0, 127);
        lv_obj_set_size(keypad_, 360, 201);
        lv_obj_clear_flag(keypad_, LV_OBJ_FLAG_SCROLLABLE);
        DrawKeys();
    }

    void Key(char value, int x, int y, int width, int height) {
        const char caption[] = {value, 0};
        auto* key = Button(keypad_, value == ' ' ? "空格" : caption,
                           x, y, width, height, [](lv_event_t* e) {
            const auto value = reinterpret_cast<intptr_t>(
                lv_obj_get_user_data(lv_event_get_current_target_obj(e)));
            auto* self = Self(e);
            lv_textarea_add_char(self->input_, static_cast<char>(value));
            lv_label_set_text(self->status_, "");
        }, this);
        lv_obj_set_user_data(key, reinterpret_cast<void*>(static_cast<intptr_t>(value)));
    }

    void DrawKeys() {
        struct Row { const char* keys; int x, y, width, height; };
        // Keep all key corners within the estimated touch area (140 px radius).
        static constexpr Row letters[] = {
            {"qwertyuiop", 53, 0, 256, 41},
            {"asdfghjkl", 47, 43, 268, 41},
            {"zxcvbnm", 65, 86, 232, 41},
        };
        static constexpr Row numbers_and_symbols[] = {
            {"12345", 53, 0, 256, 30},
            {"67890", 53, 32, 256, 30},
            {"!@#$%&", 49, 64, 264, 30},
            {"*-_.+?", 65, 96, 232, 31},
        };
        lv_obj_clean(keypad_);
        const auto rows = numeric_ ? std::span<const Row>{numbers_and_symbols} : std::span<const Row>{letters};
        for (const auto& row : rows) {
            const int count = strlen(row.keys);
            for (int i = 0; i < count; ++i) {
                const char value = !numeric_ && uppercase_ ? std::toupper(row.keys[i]) : row.keys[i];
                const int start = row.width * i / count;
                const int end = row.width * (i + 1) / count;
                Key(value, row.x + start, row.y, end - start - 2, row.height);
            }
        }
        if (!numeric_) {
            Button(keypad_, uppercase_ ? "小写" : "大写", 92, 130, 41, 31, [](lv_event_t* e) {
                auto* self = Self(e);
                self->uppercase_ = !self->uppercase_;
                self->DrawKeys();
            }, this);
        }
        Button(keypad_, numeric_ ? "ABC" : "123", numeric_ ? 92 : 136, 130, numeric_ ? 86 : 42, 31, [](lv_event_t* e) {
            auto* self = Self(e);
            self->numeric_ = !self->numeric_;
            self->DrawKeys();
        }, this);
        Key(' ', 181, 130, 42, 31);
        Button(keypad_, "删除", 226, 130, 42, 31, [](lv_event_t* e) {
            auto* self = Self(e);
            lv_textarea_delete_char(self->input_);
            lv_label_set_text(self->status_, "");
        }, this);
    }

    XiaobanDisplay* display_;
    QueueHandle_t queue_;
    Command& command_;
    bool saved_;
    std::vector<wifi_ap_record_t> networks_;
    wifi_ap_record_t selected_{};
    lv_obj_t* keypad_ = nullptr;
    lv_obj_t* input_ = nullptr;
    lv_obj_t* status_ = nullptr;
    bool uppercase_ = false;
    bool numeric_ = false;
};

std::vector<wifi_ap_record_t> Scan(bool& success) {
    std::vector<wifi_ap_record_t> records(40);
    uint16_t count = records.size();
    success = esp_wifi_scan_start(nullptr, true) == ESP_OK &&
              esp_wifi_scan_get_ap_records(&count, records.data()) == ESP_OK;
    if (!success) {
        esp_wifi_clear_ap_list();
        return {};
    }
    records.resize(count);
    std::vector<wifi_ap_record_t> available;
    for (const auto& ap : records) {
        if (!ap.ssid[0] || !Supported(ap.authmode)) {
            continue;
        }
        const bool already_listed = std::any_of(available.begin(), available.end(), [&ap](const auto& known) {
            return strcmp(reinterpret_cast<const char*>(known.ssid), reinterpret_cast<const char*>(ap.ssid)) == 0;
        });
        if (!already_listed) {
            available.push_back(ap);
        }
    }
    return available;
}
}

bool XiaobanWifiSetup::HasSavedNetwork() {
    nvs_handle_t wifi;
    if (nvs_open("wifi", NVS_READONLY, &wifi) != ESP_OK) {
        return false;
    }
    size_t length = 0;
    const bool saved = nvs_get_str(wifi, "ssid", nullptr, &length) == ESP_OK && length > 1;
    nvs_close(wifi);
    return saved;
}

void XiaobanWifiSetup::Run(XiaobanDisplay* display) {
    auto queue = xQueueCreate(1, sizeof(Action));
    auto events = xEventGroupCreate();
    ESP_ERROR_CHECK(queue && events ? ESP_OK : ESP_ERR_NO_MEM);
    Command command{};
    SetupScreen screen(display, queue, command);
    lvgl_port_lock(0);
    screen.Busy("正在扫描…");
    lvgl_port_unlock();

    ESP_ERROR_CHECK(esp_netif_init());
    if (!esp_netif_get_handle_from_ifkey("WIFI_STA_DEF")) {
        esp_netif_create_default_wifi_sta();
    }
    esp_event_handler_instance_t disconnected;
    esp_event_handler_instance_t address;
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED,
                                                        WifiStopped, events, &disconnected));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                                        GotAddress, events, &address));
    wifi_init_config_t config = WIFI_INIT_CONFIG_DEFAULT();
    config.nvs_enable = false;
    ESP_ERROR_CHECK(esp_wifi_init(&config));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());

    Action action = Action::Scan;
    for (;;) {
        if (action == Action::Back) {
            esp_restart();
        }
        if (action == Action::Scan) {
            bool success;
            auto networks = Scan(success);
            lvgl_port_lock(0);
            screen.Networks(std::move(networks), success);
            lvgl_port_unlock();
        } else {
            const auto result = Connect(command, events);
            if (result == Connection::Connected) {
                auto& manager = SsidManager::GetInstance();
                manager.AddSsid(command.ssid, command.password);
                command.ClearPassword();
                const auto& saved = manager.GetSsidList();
                const auto chosen = std::find_if(saved.begin(), saved.end(), [&command](const auto& entry) {
                    return entry.ssid == command.ssid;
                });
                if (chosen != saved.end() && chosen != saved.begin()) {
                    manager.SetDefaultSsid(chosen - saved.begin());
                }
                lvgl_port_lock(0);
                screen.Busy("连接成功，正在重启…");
                lvgl_port_unlock();
                vTaskDelay(pdMS_TO_TICKS(800));
                esp_restart();
            }
            lvgl_port_lock(0);
            screen.Retry(result);
            lvgl_port_unlock();
        }
        xQueueReceive(queue, &action, portMAX_DELAY);
    }
}
