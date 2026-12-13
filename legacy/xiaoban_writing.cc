#include "xiaoban_writing.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <memory>
#include <string>
#include <vector>

#include <cJSON.h>
#include <esp_heap_caps.h>
#include <esp_http_client.h>
#include <esp_lvgl_port.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <wifi_station.h>

#include "board.h"
#include "config.h"
#include "xiaoban_display.h"
#include "xiaoban_modal.h"

namespace {
using XiaobanModal::Button;
using XiaobanModal::Label;
constexpr int kWidth = 208;
constexpr int kHeight = 148;
constexpr size_t kPageBytes = kWidth * kHeight / 8;
constexpr size_t kMaxPages = 12;
using Ink = std::array<uint8_t, kPageBytes>;

struct Question {
    std::string id, title, material, prompt;
};

struct Reply {
    int status = 0;
    std::string text;
};

Reply Request(const std::string& route, const std::vector<uint8_t>& ink) {
    Reply reply;
    if (!WifiStation::GetInstance().IsConnected()) {
        return reply;
    }
    const std::string url = XIAOBAN_TUTOR_BASE_URL "/api/writing/" + route;
    esp_http_client_config_t config{};
    config.url = url.c_str();
    config.timeout_ms = 27000;
    config.disable_auto_redirect = true;
    config.method = ink.empty() ? HTTP_METHOD_GET : HTTP_METHOD_POST;
    auto client = esp_http_client_init(&config);
    if (!client) {
        return reply;
    }
    const auto device = Board::GetInstance().GetUuid();
    esp_http_client_set_header(client, "X-Xiaoban-Debug-Device", device.c_str());
    if (!ink.empty()) {
        esp_http_client_set_header(client, "Content-Type", "application/octet-stream");
    }
    if (esp_http_client_open(client, ink.size()) == ESP_OK) {
        size_t sent = 0;
        while (sent < ink.size()) {
            int count = esp_http_client_write(client, reinterpret_cast<const char*>(ink.data() + sent),
                                              ink.size() - sent);
            if (count <= 0) {
                break;
            }
            sent += count;
        }
        if (sent == ink.size() && esp_http_client_fetch_headers(client) >= 0) {
            reply.status = esp_http_client_get_status_code(client);
            char buffer[768];
            while (reply.text.size() < 40 * 1024) {
                int count = esp_http_client_read(client, buffer, sizeof(buffer));
                if (count <= 0) {
                    break;
                }
                reply.text.append(buffer, count);
            }
        }
        esp_http_client_close(client);
    }
    esp_http_client_cleanup(client);
    return reply;
}

const char* Field(const cJSON* item, const char* key) {
    const auto* field = cJSON_GetObjectItemCaseSensitive(item, key);
    return cJSON_IsString(field) ? field->valuestring : "";
}

bool HasInk(const Ink& ink) {
    return std::any_of(ink.begin(), ink.end(), [](uint8_t value) { return value != 0; });
}

class WritingScreen {
public:
    void Open(XiaobanDisplay* display) {
        if (!root_) {
            display_ = display;
            root_ = display_->CreateModal();
            Load();
        }
    }

private:
    struct Job {
        WritingScreen* screen;
        bool load;
        std::string route;
        std::vector<uint8_t> ink;
    };

    static WritingScreen* Self(lv_event_t* e) {
        return static_cast<WritingScreen*>(lv_event_get_user_data(e));
    }

    void ClearScreen() {
        lv_obj_clean(root_);
        canvas_ = nullptr;
        drawing_ = false;
    }

    void Close() {
        display_->CloseModal();
        root_ = nullptr;
        canvas_ = nullptr;
        heap_caps_free(pixels_);
        pixels_ = nullptr;
        std::vector<Ink>().swap(pages_);
        std::vector<Question>().swap(questions_);
    }

    void Message(const char* message) {
        ClearScreen();
        Label(root_, "手写练习", 70, 54, 220, true);
        Label(root_, message, 44, 144, 272);
    }

    void Load() {
        Message("正在加载书写题…");
        StartJob(true, "questions", {});
    }

    void StartJob(bool load, std::string route, std::vector<uint8_t> ink) {
        auto* job = new Job{this, load, std::move(route), std::move(ink)};
        if (xTaskCreate([](void* data) {
            {
                std::unique_ptr<Job> job(static_cast<Job*>(data));
                const auto reply = Request(job->route, job->ink);
                std::unique_ptr<cJSON, decltype(&cJSON_Delete)> json(
                    cJSON_Parse(reply.text.c_str()), cJSON_Delete);
                lvgl_port_lock(0);
                job->screen->Finish(job->load, reply.status, json.get());
                lvgl_port_unlock();
            }
            vTaskDelete(nullptr);
        }, "writing_http", 7168, job, 3, nullptr) != pdPASS) {
            delete job;
            Finish(load, 0, nullptr);
        }
    }

    void Finish(bool load, int status, const cJSON* result) {
        if (load) {
            const auto* rows = cJSON_GetObjectItemCaseSensitive(result, "questions");
            if (status == 200 && cJSON_IsArray(rows)) {
                const cJSON* row;
                cJSON_ArrayForEach(row, rows) {
                    Question task{Field(row, "qid"), Field(row, "title"),
                                  Field(row, "material"), Field(row, "prompt")};
                    if (!task.id.empty() && !task.prompt.empty()) {
                        questions_.push_back(std::move(task));
                    }
                }
            }
            if (questions_.empty()) {
                Message("题库加载失败，请检查小伴和电脑的网络。");
                Button(root_, "退出", 73, 244, 92, 40, [](lv_event_t* e) { Self(e)->Close(); }, this);
                Button(root_, "重新加载", 177, 244, 110, 40, [](lv_event_t* e) { Self(e)->Load(); }, this, true);
            } else {
                Pick();
            }
            return;
        }
        const auto* transcript = Field(result, "transcript");
        const auto* error = Field(result, "error");
        if (status == 200 && *transcript) {
            Result(transcript, true);
        } else {
            Result(*error ? error : "识别未完成。检查网络后可以重新提交。", false);
        }
    }

    lv_obj_t* ScrollBox(int x, int y, int w, int h) {
        auto* box = lv_obj_create(root_);
        lv_obj_remove_style_all(box);
        lv_obj_set_pos(box, x, y);
        lv_obj_set_size(box, w, h);
        lv_obj_set_scroll_dir(box, LV_DIR_VER);
        lv_obj_set_scrollbar_mode(box, LV_SCROLLBAR_MODE_AUTO);
        return box;
    }

    void TextBox(const char* content, int y, int h) {
        auto* text = Label(ScrollBox(57, y, 246, h), content, 5, 0, 233);
        lv_obj_set_style_text_align(text, LV_TEXT_ALIGN_LEFT, 0);
        lv_obj_set_style_text_line_space(text, 4, 0);
    }

    void Pick() {
        ClearScreen();
        Label(root_, "选择书写题", 70, 51, 220, true);
        auto* list = ScrollBox(54, 89, 252, 180);
        lv_obj_set_layout(list, LV_LAYOUT_FLEX);
        lv_obj_set_flex_flow(list, LV_FLEX_FLOW_COLUMN);
        lv_obj_set_style_pad_row(list, 5, 0);
        for (const auto& task : questions_) {
            const auto short_id = task.id.substr(task.id.rfind('-') + 1);
            const auto name = task.title + "  " + short_id;
            auto* button = Button(list, name.c_str(), 0, 0, 243, 39, [](lv_event_t* e) {
                auto* self = Self(e);
                self->question_ = lv_obj_get_index(lv_event_get_current_target_obj(e));
                self->Prompt();
            }, this);
            auto* label = lv_obj_get_child(button, 0);
            lv_obj_set_style_text_font(label, &font_puhui_16_4, 0);
            lv_obj_set_width(label, 226);
            lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
            lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
        }
        Button(root_, "退出", 135, 284, 90, 36, [](lv_event_t* e) { Self(e)->Close(); }, this);
    }

    void Prompt() {
        ClearScreen();
        const auto& task = questions_[question_];
        auto* title = Label(root_, task.title.c_str(), 59, 46, 242, true);
        lv_label_set_long_mode(title, LV_LABEL_LONG_DOT);
        TextBox((task.material + "\n\n" + task.prompt).c_str(), 83, 150);
        Label(root_, "提交后由 DeepSeek 转写笔迹", 49, 239, 262);
        const bool resume = !pages_.empty();
        Button(root_, resume ? "继续写" : "开始写", 183, 274, 104, 39, [](lv_event_t* e) {
            auto* self = Self(e);
            if (self->pages_.empty()) {
                self->pages_.reserve(kMaxPages);
                self->pages_.emplace_back();
                self->page_ = 0;
                self->can_undo_ = false;
            }
            self->Edit();
        }, this, true);
        Button(root_, resume ? "退出" : "重新选题", 73, 274, 102, 39, [](lv_event_t* e) {
            auto* self = Self(e);
            if (self->pages_.empty()) {
                self->Pick();
            } else {
                self->ConfirmExit();
            }
        }, this);
    }

    void ConfirmExit() {
        if (std::none_of(pages_.begin(), pages_.end(), HasInk)) {
            Close();
            return;
        }
        ClearScreen();
        Label(root_, "退出会清空本题笔迹", 54, 123, 252);
        Button(root_, "继续写", 71, 209, 106, 40, [](lv_event_t* e) { Self(e)->Edit(); }, this, true);
        Button(root_, "退出", 185, 209, 104, 40, [](lv_event_t* e) { Self(e)->Close(); }, this);
    }

    void Edit() {
        ClearScreen();
        if (!pixels_) {
            pixels_ = static_cast<uint16_t*>(heap_caps_aligned_alloc(
                64, kWidth * kHeight * sizeof(uint16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
        }
        if (!pixels_) {
            Result("屏幕内存不足，请退出后重试。", false);
            return;
        }
        Button(root_, "看题", 107, 50, 66, 34, [](lv_event_t* e) { Self(e)->Prompt(); }, this);
        Button(root_, "退出", 186, 50, 66, 34, [](lv_event_t* e) { Self(e)->ConfirmExit(); }, this);
        canvas_ = lv_canvas_create(root_);
        lv_canvas_set_buffer(canvas_, pixels_, kWidth, kHeight, LV_COLOR_FORMAT_RGB565);
        lv_obj_set_pos(canvas_, (360 - kWidth) / 2, 90);
        lv_obj_add_flag(canvas_, LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_PRESS_LOCK);
        lv_obj_add_event_cb(canvas_, Draw, LV_EVENT_ALL, this);
        previous_ = Button(root_, "上一页", 76, 246, 68, 32, [](lv_event_t* e) {
            Self(e)->ChangePage(-1);
        }, this);
        count_ = Label(root_, "", 145, 252, 70);
        next_ = Button(root_, "下一页", 216, 246, 68, 32, [](lv_event_t* e) {
            Self(e)->ChangePage(1);
        }, this);
        undo_button_ = Button(root_, "撤回", 77, 285, 53, 34, [](lv_event_t* e) {
            auto* self = Self(e);
            self->pages_[self->page_] = self->undo_;
            self->can_undo_ = false;
            self->Redraw();
        }, this);
        clear_ = Button(root_, "清本页", 134, 285, 64, 34, [](lv_event_t* e) {
            auto* self = Self(e);
            self->Remember();
            self->pages_[self->page_].fill(0);
            self->Redraw();
        }, this);
        submit_ = Button(root_, "识别", 203, 285, 80, 34, [](lv_event_t* e) { Self(e)->Submit(); }, this, true);
        Redraw();
    }

    static void Enable(lv_obj_t* button, bool on) {
        if (on) {
            lv_obj_remove_state(button, LV_STATE_DISABLED);
        } else {
            lv_obj_add_state(button, LV_STATE_DISABLED);
        }
    }

    void UpdateControls() {
        lv_label_set_text_fmt(count_, "%u/%u", unsigned(page_ + 1), unsigned(kMaxPages));
        Enable(previous_, page_ > 0);
        Enable(next_, page_ + 1 < kMaxPages &&
                      (page_ + 1 < pages_.size() || HasInk(pages_[page_])));
        Enable(undo_button_, can_undo_);
        Enable(clear_, HasInk(pages_[page_]));
        Enable(submit_, std::any_of(pages_.begin(), pages_.end(), HasInk));
    }

    void ChangePage(int direction) {
        page_ = static_cast<size_t>(static_cast<int>(page_) + direction);
        if (page_ == pages_.size()) {
            pages_.emplace_back();
        }
        can_undo_ = false;
        Redraw();
    }

    void Remember() {
        undo_ = pages_[page_];
        can_undo_ = true;
    }

    void Redraw() {
        const auto ink = lv_color_to_u16(lv_color_hex(0x263E34));
        const auto paper = lv_color_to_u16(lv_color_hex(0xFFFCF3));
        const auto guide = lv_color_to_u16(lv_color_hex(0xC9D7C8));
        const auto& page = pages_[page_];
        for (int y = 0; y < kHeight; ++y) {
            for (int x = 0; x < kWidth; ++x) {
                const int pixel = y * kWidth + x;
                const bool written = page[pixel / 8] & (0x80 >> (pixel % 8));
                pixels_[pixel] = written ? ink : y == kHeight / 2 ? guide : paper;
            }
        }
        lv_obj_invalidate(canvas_);
        UpdateControls();
    }

    void Dot(int x, int y) {
        const auto ink = lv_color_to_u16(lv_color_hex(0x263E34));
        for (int dy = -2; dy <= 2; ++dy) {
            for (int dx = -2; dx <= 2; ++dx) {
                const int nx = x + dx;
                const int ny = y + dy;
                if (dx * dx + dy * dy <= 4 && nx >= 0 && nx < kWidth && ny >= 0 && ny < kHeight) {
                    const int index = ny * kWidth + nx;
                    pages_[page_][index / 8] |= 0x80 >> (index % 8);
                    pixels_[index] = ink;
                }
            }
        }
    }

    static void Draw(lv_event_t* event) {
        auto* self = Self(event);
        const auto code = lv_event_get_code(event);
        if (code == LV_EVENT_RELEASED || code == LV_EVENT_PRESS_LOST) {
            self->drawing_ = false;
            if (self->canvas_) {
                self->UpdateControls();
            }
            return;
        }
        if (code != LV_EVENT_PRESSED && code != LV_EVENT_PRESSING) {
            return;
        }
        auto* indev = lv_indev_active();
        if (!indev) {
            return;
        }
        lv_point_t point;
        lv_indev_get_point(indev, &point);
        lv_area_t area;
        lv_obj_get_coords(self->canvas_, &area);
        point.x -= area.x1;
        point.y -= area.y1;
        if (point.x < 0 || point.y < 0 || point.x >= kWidth || point.y >= kHeight) {
            self->drawing_ = false;
            return;
        }
        if (code == LV_EVENT_PRESSED) {
            self->Remember();
        }
        if (!self->drawing_) {
            self->last_ = point;
            self->drawing_ = true;
        }
        const int dx = point.x - self->last_.x;
        const int dy = point.y - self->last_.y;
        const int steps = std::max({std::abs(dx), std::abs(dy), 1});
        for (int step = 0; step <= steps; ++step) {
            self->Dot(self->last_.x + dx * step / steps, self->last_.y + dy * step / steps);
        }
        self->last_ = point;
        lv_obj_invalidate(self->canvas_);
    }

    void Submit() {
        std::vector<uint8_t> ink;
        ink.reserve(pages_.size() * kPageBytes);
        for (const auto& page : pages_) {
            if (HasInk(page)) {
                ink.insert(ink.end(), page.begin(), page.end());
            }
        }
        Message("正在识别笔迹…");
        StartJob(false, "recognize?qid=" + questions_[question_].id, std::move(ink));
    }

    void Result(const char* message, bool success) {
        ClearScreen();
        Label(root_, success ? "识别结果" : "识别未完成", 62, 50, 236, true);
        TextBox(message, 94, 168);
        Button(root_, "返回笔迹", 76, 278, 100, 39, [](lv_event_t* e) { Self(e)->Edit(); }, this, true);
        Button(root_, "退出", 184, 278, 100, 39, [](lv_event_t* e) { Self(e)->Close(); }, this);
    }

    XiaobanDisplay* display_ = nullptr;
    lv_obj_t* root_ = nullptr;
    lv_obj_t* canvas_ = nullptr;
    lv_obj_t* count_ = nullptr;
    lv_obj_t* previous_ = nullptr;
    lv_obj_t* next_ = nullptr;
    lv_obj_t* undo_button_ = nullptr;
    lv_obj_t* clear_ = nullptr;
    lv_obj_t* submit_ = nullptr;
    uint16_t* pixels_ = nullptr;
    std::vector<Question> questions_;
    std::vector<Ink> pages_;
    Ink undo_{};
    lv_point_t last_{};
    size_t question_ = 0;
    size_t page_ = 0;
    bool drawing_ = false;
    bool can_undo_ = false;
};
}

void XiaobanWriting::Open(XiaobanDisplay* display) {
    static WritingScreen screen;
    screen.Open(display);
}
