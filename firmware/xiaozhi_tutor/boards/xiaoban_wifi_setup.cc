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
#include <nvs.h>
#include <ssid_manager.h>

#include "xiaoban_display.h"
#include "xiaoban_modal.h"

namespace {
using XiaobanModal::Button;
using XiaobanModal::Label;

enum class Action { Scan, Connect, Back };
struct Command {
    Action action;
    char ssid[33];
    char password[65];
    uint8_t bssid[6];
    uint8_t channel;
    wifi_auth_mode_t auth;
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
    if (esp_wifi_set_config(WIFI_IF_STA, &config) != ESP_OK || esp_wifi_connect() != ESP_OK) {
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
    SetupScreen(XiaobanDisplay* display, QueueHandle_t queue)
        : display_(display), queue_(queue), saved_(XiaobanWifiSetup::HasSavedNetwork()) {}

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
        lv_obj_set_pos(list, 44, 104);
        lv_obj_set_size(list, 272, 163);
        lv_obj_set_layout(list, LV_LAYOUT_FLEX);
        lv_obj_set_flex_flow(list, LV_FLEX_FLOW_COLUMN);
        lv_obj_set_style_pad_row(list, 5, 0);
        lv_obj_set_scroll_dir(list, LV_DIR_VER);
        lv_obj_set_scrollbar_mode(list, LV_SCROLLBAR_MODE_AUTO);
        for (auto& ap : networks_) {
            std::string name(reinterpret_cast<const char*>(ap.ssid));
            name += ap.authmode == WIFI_AUTH_OPEN ? "  (开放)" : "";
            auto* button = Button(list, name.c_str(), 0, 0, 263, 38, [](lv_event_t* e) {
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
            lv_obj_set_width(label, 246);
            lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
            lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
        }
        Button(parent, "重新扫描", saved_ ? 90 : 125, 280, 110, 36, [](lv_event_t* e) {
            Self(e)->Send(Action::Scan);
        }, this, true);
        if (saved_) {
            Button(parent, "返回", 207, 280, 64, 36, [](lv_event_t* e) {
                Self(e)->Send(Action::Back);
            }, this);
        }
    }

    void Retry(Connection result) {
        const char* error = result == Connection::Rejected
            ? "连接失败，请检查密码" : "未取得地址，请重试";
        if (selected_.authmode == WIFI_AUTH_OPEN) {
            Networks(std::move(networks_), true, error);
            return;
        }
        Password(error);
    }

private:
    static SetupScreen* Self(lv_event_t* event) {
        return static_cast<SetupScreen*>(lv_event_get_user_data(event));
    }

    void Send(Action action) {
        Command command{};
        command.action = action;
        if (action == Action::Connect) {
            memcpy(command.ssid, selected_.ssid, sizeof(command.ssid));
            memcpy(command.bssid, selected_.bssid, sizeof(command.bssid));
            command.channel = selected_.primary;
            command.auth = selected_.authmode;
            if (command.auth != WIFI_AUTH_OPEN) {
                const char* value = lv_textarea_get_text(input_);
                const size_t length = strlen(value);
                if (length < 8 || length > 64 || (length == 64 &&
                    !std::all_of(value, value + length, [](unsigned char c) { return std::isxdigit(c); }))) {
                    lv_label_set_text(status_, "检查密码长度或格式");
                    return;
                }
                memcpy(command.password, value, length);
                lv_textarea_set_text(input_, "");
            }
        }
        if (xQueueSend(queue_, &command, 0) == pdTRUE) {
            Busy(action == Action::Connect ? "正在连接…" : action == Action::Scan ? "正在扫描…" : "正在返回…");
        }
    }

    void Password(const char* message = "") {
        auto* parent = display_->CreateModal();
        auto* title = Label(parent, reinterpret_cast<const char*>(selected_.ssid), 104, 52, 152, true);
        lv_label_set_long_mode(title, LV_LABEL_LONG_DOT);
        auto* back = Button(parent, LV_SYMBOL_LEFT, 63, 49, 36, 32, [](lv_event_t* e) {
            auto* self = Self(e);
            lv_textarea_set_text(self->input_, "");
            self->Networks(std::move(self->networks_), true);
        }, this);
        auto* connect = Button(parent, LV_SYMBOL_RIGHT, 261, 49, 36, 32, [](lv_event_t* e) {
            Self(e)->Send(Action::Connect);
        }, this, true);
        for (auto* action : {back, connect}) {
            lv_obj_set_style_radius(action, LV_RADIUS_CIRCLE, 0);
            lv_obj_set_style_text_font(lv_obj_get_child(action, 0), LV_FONT_DEFAULT, 0);
        }
        input_ = lv_textarea_create(parent);
        lv_obj_set_pos(input_, 68, 82);
        lv_obj_set_size(input_, 174, 28);
        lv_obj_set_style_pad_ver(input_, 5, 0);
        lv_obj_set_style_text_font(input_, &font_puhui_16_4, LV_PART_TEXTAREA_PLACEHOLDER);
        lv_textarea_set_one_line(input_, true);
        lv_textarea_set_placeholder_text(input_, "输入 Wi-Fi 密码");
        lv_textarea_set_password_mode(input_, true);
        lv_textarea_set_password_show_time(input_, 0);
        lv_textarea_set_max_length(input_, 64);
        Button(parent, "显示", 248, 82, 43, 28, [](lv_event_t* e) {
            auto* self = Self(e);
            const bool hide = !lv_textarea_get_password_mode(self->input_);
            lv_textarea_set_password_mode(self->input_, hide);
            lv_label_set_text(lv_obj_get_child(lv_event_get_current_target_obj(e), 0), hide ? "显示" : "隐藏");
        }, this);
        status_ = Label(parent, message, 91, 28, 178);
        lv_obj_set_style_text_color(status_, lv_color_hex(0x7D4839), 0);
        lv_label_set_long_mode(status_, LV_LABEL_LONG_DOT);
        keypad_ = lv_obj_create(parent);
        lv_obj_remove_style_all(keypad_);
        lv_obj_set_pos(keypad_, 0, 112);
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
        // Each row uses the width of the circle available at its outer edge.
        static constexpr Row letters[] = {
            {"qwertyuiop", 16, 4, 328, 43},
            {"asdfghjkl", 15, 51, 330, 44},
            {"zxcvbnm", 21, 99, 318, 44},
        };
        static constexpr Row numbers_and_symbols[] = {
            {"1234567890", 18, 0, 324, 38},
            {"!@#$%^&*()-", 10, 41, 340, 38},
            {"_+=[]{}\\|;:", 15, 82, 330, 38},
            {"'\",.<>?/`~", 34, 123, 292, 38},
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
            Button(keypad_, uppercase_ ? "小写" : "大写", 68, 174, 42, 25, [](lv_event_t* e) {
                auto* self = Self(e);
                self->uppercase_ = !self->uppercase_;
                self->DrawKeys();
            }, this);
        }
        Button(keypad_, numeric_ ? "英文字母" : "数字符号", numeric_ ? 92 : 115, 174, 72, 25, [](lv_event_t* e) {
            auto* self = Self(e);
            self->numeric_ = !self->numeric_;
            self->DrawKeys();
        }, this);
        Key(' ', numeric_ ? 170 : 192, 174, 43, 25);
        Button(keypad_, "删除", numeric_ ? 218 : 240, 174, 43, 25, [](lv_event_t* e) {
            lv_textarea_delete_char(Self(e)->input_);
        }, this);
    }

    XiaobanDisplay* display_;
    QueueHandle_t queue_;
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
    auto queue = xQueueCreate(1, sizeof(Command));
    auto events = xEventGroupCreate();
    ESP_ERROR_CHECK(queue && events ? ESP_OK : ESP_ERR_NO_MEM);
    SetupScreen screen(display, queue);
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

    Command command{Action::Scan};
    for (;;) {
        if (command.action == Action::Back) {
            esp_restart();
        }
        if (command.action == Action::Scan) {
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
        xQueueReceive(queue, &command, portMAX_DELAY);
    }
}
