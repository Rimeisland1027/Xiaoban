#include "xiaoban_display.h"
#include "xiaoban_lan.h"
#include "wifi_station.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <string_view>

#include <esp_heap_caps.h>
#include <esp_log.h>
#include <esp_timer.h>

#include "application.h"
#include "config.h"
#include "xiaoban_reader.h"
#include "tutor_glyph.h"

LV_FONT_DECLARE(font_puhui_16_4);
LV_FONT_DECLARE(font_puhui_20_4);
#include "xiaoban_reader_font.h"

namespace {
constexpr char kTag[] = "XiaobanScene";
constexpr uint32_t kPaper = 0xf5f2e6;
constexpr uint32_t kInk = 0x1a3833;
constexpr uint32_t kAccent = 0x286b5a;
constexpr uint32_t kSoft = 0xdcebe1;
constexpr uint32_t kMuted = 0x416057;
constexpr uint32_t kRetry = 0x9a512e;
constexpr int kCardWidth = 260;
constexpr int kCardHeight = 170;

void Visible(lv_obj_t* object, bool visible) {
    if (!object) return;
    if (visible) lv_obj_remove_flag(object, LV_OBJ_FLAG_HIDDEN);
    else lv_obj_add_flag(object, LV_OBJ_FLAG_HIDDEN);
}

void Text(lv_obj_t* label, const char* value) {
    if (std::strcmp(lv_label_get_text(label), value) != 0) lv_label_set_text(label, value);
}

lv_obj_t* Block(lv_obj_t* parent, uint32_t color, int radius) {
    auto* obj = lv_obj_create(parent);
    lv_obj_remove_style_all(obj);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(obj, lv_color_hex(color), 0);
    lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(obj, radius, 0);
    return obj;
}

lv_obj_t* Label(lv_obj_t* parent, const lv_font_t* font, uint32_t color) {
    auto* label = lv_label_create(parent);
    lv_obj_set_style_text_font(label, font, 0);
    lv_obj_set_style_text_color(label, lv_color_hex(color), 0);
    lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
    lv_label_set_long_mode(label, LV_LABEL_LONG_WRAP);
    lv_label_set_text(label, "");
    return label;
}

lv_obj_t* Button(lv_obj_t* parent, int width, int height) {
    auto* button = Block(parent, kSoft, 12);
    lv_obj_add_flag(button, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_size(button, width, height);
    return button;
}

std::vector<std::string> Lines(std::string_view text, const lv_font_t* font, int width) {
    return xiaoban_text::WrapLines(text, width, [font](std::string_view line) {
        const std::string terminated(line);
        return lv_text_get_width(terminated.c_str(), terminated.size(), font, 0);
    });
}

std::string Wrapped(std::string_view text, const lv_font_t* font, int width) {
    const auto lines = Lines(text, font, width);
    return xiaoban_text::JoinLines(lines, 0, lines.size());
}

int Height(const std::string& text, const lv_font_t* font, int width, int line_spacing = 3) {
    const int count = Lines(text, font, width).size();
    return count * font->line_height + std::max(0, count - 1) * line_spacing;
}

void LogBodyWrap(lv_obj_t* label, const char* mode) {
    const std::string_view text(lv_label_get_text(label));
    const auto count = std::count_if(text.begin(), text.end(), [](unsigned char byte) {
        return (byte & 0xc0) != 0x80;
    });
    if (count < 2) return;
    lv_obj_update_layout(label);
    lv_point_t first{}, last{};
    lv_label_get_letter_pos(label, 0, &first);
    lv_label_get_letter_pos(label, count - 1, &last);
    const int line_height = lv_obj_get_style_text_font(label, 0)->line_height +
                            lv_obj_get_style_text_line_space(label, 0);
    const int lines = 1 + std::max<int32_t>(0, (last.y - first.y) / line_height);
    ESP_LOGI(kTag, "round UI wrap mode=%s lines=%d width=%ld", mode, lines,
             static_cast<long>(lv_obj_get_content_width(label)));
}

std::vector<std::string> Pages(const std::string& text, int width, int height,
                               const lv_font_t* font = ReviewFont(font_puhui_20_4)) {
    constexpr int line_spacing = 3;
    const size_t lines_per_page = std::max<int>(1, (height + line_spacing) / (font->line_height + line_spacing));
    const auto lines = Lines(text, font, width);
    std::vector<std::string> pages;
    for (size_t start = 0; start < lines.size(); start += lines_per_page) {
        pages.push_back(xiaoban_text::JoinLines(lines, start, std::min(start + lines_per_page, lines.size())));
    }
    return pages;
}

struct Rect {
    int x0 = DISPLAY_WIDTH, y0 = DISPLAY_HEIGHT, x1 = -1, y1 = -1;
    bool valid() const { return x1 >= x0 && y1 >= y0; }
    int width() const { return x1 - x0 + 1; }
    int height() const { return y1 - y0 + 1; }
};

bool Pixel(const uint8_t* bits, int x, int y) {
    return bits[y * (DISPLAY_WIDTH / 8) + x / 8] & (0x80 >> (x % 8));
}

Rect Bounds(const uint8_t* bits, Rect roi = {0, 0, DISPLAY_WIDTH - 1, DISPLAY_HEIGHT - 1}) {
    Rect found;
    for (int y = roi.y0; y <= roi.y1; ++y) {
        for (int x = roi.x0; x <= roi.x1; ++x) {
            if (!Pixel(bits, x, y)) continue;
            found.x0 = std::min(found.x0, x);
            found.x1 = std::max(found.x1, x);
            found.y0 = std::min(found.y0, y);
            found.y1 = std::max(found.y1, y);
        }
    }
    return found;
}

// A single centered reading row has a 75 × 79 target frame in the existing protocol.
Rect ReadingFrame(const uint8_t* bits, const Rect& occupied) {
    if (occupied.y0 != 141 || occupied.y1 != 219) return {};
    for (int x = occupied.x0; x + 74 <= occupied.x1; ++x) {
        int top = 0;
        int bottom = 0;
        for (int col = x; col <= x + 74; ++col) {
            top += Pixel(bits, col, 141);
            bottom += Pixel(bits, col, 219);
        }
        if (top == 75 && bottom == 75 && Pixel(bits, x, 180) && Pixel(bits, x + 74, 180)) {
            return {x, 141, x + 74, 219};
        }
    }
    return {};
}

uint16_t Shade(int alpha, int steps) {
    const auto blend = [alpha, steps](int shift) {
        return (((kInk >> shift) & 255) * alpha + ((kPaper >> shift) & 255) * (steps - alpha) +
                steps / 2) / steps;
    };
    return lv_color_to_u16(lv_color_make(blend(16), blend(8), blend(0)));
}

int DrawReadingGlyph(uint16_t* out, const uint8_t* gray, int center_y) {
    uint16_t shades[16];
    for (int alpha = 0; alpha < 16; ++alpha) shades[alpha] = Shade(alpha, 15);
    const int x0 = (kCardWidth - tutor_glyph::kWidth) / 2;
    const int y0 = center_y - tutor_glyph::kHeight / 2;
    int edge_pixels = 0;
    for (int y = 0; y < tutor_glyph::kHeight; ++y) {
        auto* row = out + (y0 + y) * kCardWidth + x0;
        for (int x = 0; x < tutor_glyph::kWidth; x += 2) {
            const uint8_t pair = *gray++;
            const uint8_t left = pair >> 4;
            const uint8_t right = pair & 15;
            row[x] = shades[left];
            row[x + 1] = shades[right];
            edge_pixels += (left > 0 && left < 15) + (right > 0 && right < 15);
        }
    }
    return edge_pixels;
}

int Composite(uint16_t* out, const uint8_t* bits, const Rect& source, int limit_x,
              int limit_y, int center_y) {
    const int width = std::max(1, std::min(limit_x, limit_y * source.width() / source.height()));
    const int height = std::max(1, width * source.height() / source.width());
    const int x0 = (kCardWidth - width) / 2;
    const int y0 = center_y - height / 2;
    uint16_t shades[17];
    for (int alpha = 0; alpha <= 16; ++alpha) {
        shades[alpha] = Shade(alpha, 16);
    }

    const auto sample = [bits, &source](int x, int y) {
        return x >= 0 && y >= 0 && x < source.width() && y < source.height() &&
               Pixel(bits, source.x0 + x, source.y0 + y);
    };
    int edge_pixels = 0;
    for (int y = -1; y <= height; ++y) {
        if (y0 + y < 0 || y0 + y >= kCardHeight) continue;
        const int fy = ((2 * y + 1) * source.height() * 128) / height - 128;
        const int sy = fy >> 8;
        const int dy = fy & 255;
        for (int x = -1; x <= width; ++x) {
            if (x0 + x < 0 || x0 + x >= kCardWidth) continue;
            const int fx = ((2 * x + 1) * source.width() * 128) / width - 128;
            const int sx = fx >> 8;
            const int dx = fx & 255;
            // Evaluate 1-bit coverage at the destination pixel center using four source pixels.
            const int top = sample(sx, sy) * (256 - dx) + sample(sx + 1, sy) * dx;
            const int bottom = sample(sx, sy + 1) * (256 - dx) + sample(sx + 1, sy + 1) * dx;
            const int alpha = (top * (256 - dy) + bottom * dy + 2048) >> 12;
            if (alpha == 0) continue;
            out[(y0 + y) * kCardWidth + x0 + x] = shades[alpha];
            if (alpha < 16) ++edge_pixels;
        }
    }
    return edge_pixels;
}
}  // namespace

void XiaobanDisplay::BuildScene() {
    if (scene_) return;
    auto* screen = lv_screen_active();
    scene_ = Block(screen, kPaper, 0);
    lv_obj_set_size(scene_, DISPLAY_WIDTH, DISPLAY_HEIGHT);
    // Keep LVGL notifications and essential system indicators on top of the custom content.
    lv_obj_set_parent(status_bar_, scene_);
    lv_obj_set_pos(status_bar_, 84, 13);
    lv_obj_set_width(status_bar_, 192);
    lv_obj_set_style_bg_opa(status_bar_, LV_OPA_TRANSP, 0);
    lv_obj_set_style_text_color(status_bar_, lv_color_hex(kMuted), 0);
    Visible(Display::network_label_, false);  // The drawer has its own network label.
    Visible(container_, false);
    lv_obj_move_foreground(low_battery_popup_);

    auto* orbit = Block(scene_, kPaper, LV_RADIUS_CIRCLE);
    lv_obj_set_style_bg_opa(orbit, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(orbit, 1, 0);
    lv_obj_set_style_border_color(orbit, lv_color_hex(0xe2ddd0), 0);
    lv_obj_set_size(orbit, 332, 332);
    lv_obj_set_pos(orbit, 14, 14);

    face_ = Block(scene_, kSoft, LV_RADIUS_CIRCLE);
    for (auto*& eye : eyes_) eye = Block(face_, kAccent, LV_RADIUS_CIRCLE);
    mouth_ = Block(face_, kAccent, LV_RADIUS_CIRCLE);
    heading_ = Label(scene_, ReviewFont(font_puhui_16_4), kMuted);
    daily_ = Label(scene_, ReviewFont(font_puhui_16_4), kAccent);
    lv_obj_set_size(daily_, 148, 23);
    lv_obj_set_pos(daily_, 106, 21);
    Visible(daily_, false);
    lv_obj_set_width(heading_, 220);
    status_ = Label(scene_, ReviewFont(font_puhui_16_4), kAccent);
    lv_obj_set_width(status_, 220);
    question_ = Label(scene_, ReviewFont(font_puhui_16_4), kMuted);
    lv_obj_set_width(question_, 216);
    lv_obj_set_style_radius(question_, 16, 0);
    lv_obj_set_style_bg_color(question_, lv_color_hex(kSoft), 0);
    lv_obj_set_style_bg_opa(question_, LV_OPA_COVER, 0);
    lv_obj_set_style_pad_all(question_, 5, 0);
    body_ = Label(scene_, ReviewFont(font_puhui_20_4), kInk);
    lv_obj_set_style_text_line_space(body_, 3, 0);
    lv_obj_set_width(body_, 244);
    lv_obj_set_height(body_, 158);
    // The fixed area limits the page height; WRAP still breaks lines at the safe width.
    lv_label_set_long_mode(body_, LV_LABEL_LONG_WRAP);
    for (auto label : {heading_, body_})
        lv_obj_add_event_cb(label, DrawEmphasis, LV_EVENT_DRAW_MAIN_END, this);

    previous_ = Button(scene_, 44, 35);
    next_ = Button(scene_, 44, 35);
    lv_obj_set_pos(previous_, 101, 282);
    lv_obj_set_pos(next_, 215, 282);
    auto* previous_text = Label(previous_, ReviewFont(font_puhui_20_4), kAccent);
    auto* next_text = Label(next_, ReviewFont(font_puhui_20_4), kAccent);
    Text(previous_text, "<");
    Text(next_text, ">");
    lv_obj_center(previous_text);
    lv_obj_center(next_text);
    lv_obj_add_event_cb(previous_, OnPager, LV_EVENT_CLICKED, this);
    lv_obj_add_event_cb(next_, OnPager, LV_EVENT_CLICKED, this);
    page_label_ = Label(scene_, ReviewFont(font_puhui_16_4), kMuted);
    lv_obj_set_width(page_label_, 62);
    lv_obj_set_pos(page_label_, 149, 291);

    for (size_t i = 0; i < option_buttons_.size(); ++i) {
        auto* button = option_buttons_[i] = Button(scene_, 116, 45);
        option_letters_[i] = Label(button, ReviewFont(font_puhui_20_4), kAccent);
        option_labels_[i] = Label(button, ReviewFont(font_puhui_20_4), kInk);
        lv_obj_set_style_text_align(option_labels_[i], LV_TEXT_ALIGN_LEFT, 0);
        lv_obj_set_style_text_line_space(option_labels_[i], 0, 0);
        lv_obj_add_event_cb(button, OnOption, LV_EVENT_CLICKED, this);
    }
    lv_obj_move_foreground(status_bar_);
    ApplyFacePose(this, 0);
    ShowView(View::Idle);
    lv_timer_create(TickScene, 105, this);
    ESP_LOGI(kTag, "round UI ready");
}

void XiaobanDisplay::ApplyFacePose(void* context, int32_t value) {
    auto& self = *static_cast<XiaobanDisplay*>(context);
    self.face_pose_ = value;
    const int width = 122 - (74 * value) / 256;
    const int height = 92 - (55 * value) / 256;
    const int center_y = 166 - (108 * value) / 256;
    lv_obj_set_size(self.face_, width, height);
    lv_obj_set_pos(self.face_, (DISPLAY_WIDTH - width) / 2, center_y - height / 2);
    self.UpdateFace();

}

void XiaobanDisplay::UpdateFace() {
    const int width = 122 - (74 * face_pose_) / 256;
    const int height = 92 - (55 * face_pose_) / 256;
    const int64_t ms = esp_timer_get_time() / 1000;
    const bool blink = ms % 4100 < 135;
    const bool speaking = last_state_ == kDeviceStateSpeaking;
    const int eye_height = blink ? 2 : height / 4;
    for (size_t i = 0; i < eyes_.size(); ++i) {
        lv_obj_set_size(eyes_[i], std::max(4, width / 10), eye_height);
        lv_obj_set_pos(eyes_[i], width * (i ? 62 : 28) / 100, height / 3 - (thinking_ && ms < turn_until_ ? 2 : 0) + (blink ? height / 10 : 0));
    }
    const bool smile = ms < celebrate_until_ || happy_ || (feedback_until_ > ms && feedback_ == "答对了");
    const int mouth_width = width / (smile ? 4 : 6);
    const int mouth_height = speaking && ms % 390 < 190 ? height / 5 : std::max(2, height / 11);
    lv_obj_set_size(mouth_, mouth_width, mouth_height);
    lv_obj_set_pos(mouth_, (width - mouth_width) / 2, height * 66 / 100);
}

void XiaobanDisplay::TickScene(lv_timer_t* timer) {
    auto& self = *static_cast<XiaobanDisplay*>(lv_timer_get_user_data(timer));
    const auto& app = Application::GetInstance();
    const auto state = app.GetDeviceState();
    const bool changed = state != self.last_state_;
    self.last_state_ = state;
    if (changed && state == kDeviceStateIdle) {
        Visible(self.daily_, false);
        Visible(self.status_bar_, true);
        self.celebrate_until_ = 0;
        self.card_visible_ = false;
        self.text_view_ = View::Idle;
        self.question_text_.clear();
        self.reply_text_.clear();
        self.append_reply_ = false;
        self.selected_option_ = 0;
        self.feedback_.clear();
        self.ShowView(View::Idle);
    } else if (changed && state == kDeviceStateListening) {
        self.append_reply_ = false;
    }
    const auto now = esp_timer_get_time() / 1000;
    if (self.celebrate_until_) {
        const auto left = std::max<int64_t>(0, self.celebrate_until_ - now);
        lv_obj_set_y(self.daily_, 21 - (left % 600 < 300 ? left % 300 : 300 - left % 300) / 60);
        if (!left) self.celebrate_until_ = 0;
    }
    if (self.drawer_open_ && self.network_label_ && now >= self.network_refresh_) {
        self.network_refresh_ = now + 750;
        auto& wifi = WifiStation::GetInstance();
        const bool connected = wifi.IsConnected();
        std::string ssid = connected ? wifi.GetSsid() : "Wi-Fi 未连接";
        if (ssid.size()>23) {
            size_t end=21;
            while (end && (ssid[end]&0xc0)==0x80) --end;
            ssid.resize(end); ssid+="...";
        }
        Text(self.network_label_, (ssid+"\n"+(connected ? xiaoban_lan::Status() : "请检查热点")).c_str());
    }
    if (!self.feedback_.empty() && self.feedback_until_ <= now) {
        self.feedback_.clear();
        self.DrawPage();
    }
    const char* status = state == kDeviceStateConnecting ? "正在连接" :
                         state == kDeviceStateSpeaking ? "小伴在说" :
                         state == kDeviceStateListening ? "我在听" : "呼叫小伴";
    if (state == kDeviceStateIdle || state == kDeviceStateStarting) {
        // Read cached state only. The feed task handles discovery, and its previous
        // host can still be cached briefly after the Wi-Fi disconnect event.
        if (!WifiStation::GetInstance().IsConnected()) status = "正在连接 Wi-Fi";
        else if (xiaoban_lan::Host().empty()) status = "正在搜索服务器";
        else if (state == kDeviceStateStarting) status = "正在启动";
    }
    if (self.view_ == View::Choice && state == kDeviceStateListening) status = "说字母或点选答案";
    if (self.view_ == View::Reader && self.PageCount() > 1 && state != kDeviceStateSpeaking) status = "左右滑动翻页";
    if (!self.feedback_.empty()) status = self.feedback_.c_str();
    if (app.IsTutorDebugPreparing()) status = "准备题目";
    if (state == kDeviceStateIdle || state == kDeviceStateSpeaking) self.turn_until_ = 0;
    if (now < self.turn_until_) {
        static const char* wait[] = {"我在听.", "我在听..", "我在听..."};
        static const char* think[] = {"让我想一想.", "让我想一想..", "让我想一想..."};
        status = (self.thinking_ ? think : wait)[(now / 350) % 3];
    }
    Text(self.status_, status);
    self.UpdateFace();
}

void XiaobanDisplay::ShowView(View view) {
    const bool changed = view != view_;
    view_ = view;
    const int target = view == View::Idle ? 0 : 256;
    if (target != face_target_) {
        face_target_ = target;
        lv_anim_t animation;
        lv_anim_init(&animation);
        lv_anim_set_var(&animation, this);
        lv_anim_set_exec_cb(&animation, ApplyFacePose);
        lv_anim_set_values(&animation, face_pose_, target);
        lv_anim_set_duration(&animation, 240);
        lv_anim_set_path_cb(&animation, lv_anim_path_ease_out);
        lv_anim_start(&animation);
    }
    DrawPage();
    if (changed) {
        constexpr const char* names[] = {"idle", "chat", "reader", "choice", "reading"};
        ESP_LOGI(kTag, "round UI view=%s pages=%u", names[static_cast<int>(view)], unsigned(PageCount()));
    }
}

size_t XiaobanDisplay::PageCount() const {
    if (view_ == View::Reader) return text_pages_.size();
    if (view_ != View::Choice) return 1;
    const size_t intro = stem_pages_.empty() ? 0 : stem_pages_.size() - 1;
    return intro + (options_.size() + choices_per_page_ - 1) / choices_per_page_;
}

// A second ink pass keeps the original advances, line breaks and hit areas.
void XiaobanDisplay::DrawEmphasis(lv_event_t* e) {
    auto& self = *static_cast<XiaobanDisplay*>(lv_event_get_user_data(e));
    auto* obj = static_cast<lv_obj_t*>(lv_event_get_target(e));
    const bool passage = self.view_ == View::Reader && !self.reader_prompt_.empty();
    if (self.view_ != View::Reading && self.view_ != View::Choice &&
        !passage && !self.tutor_caption_) return;
    const char* text = lv_label_get_text(obj);
    if (!text || !*text) return;
    lv_area_t area;
    lv_obj_get_content_coords(obj, &area);
    lv_draw_label_dsc_t d;
    lv_draw_label_dsc_init(&d);
    lv_obj_init_draw_label_dsc(obj, LV_PART_MAIN, &d);
    auto* layer = lv_event_get_layer(e);
    if (!passage || obj == self.heading_) {
        area.x1++; area.x2++;
        d.text = text;
        d.text_local = 1;
        lv_draw_label(layer, &d, &area);
        return;
    }
    // Locate labels in the unwrapped passage, including those split across lines/pages.
    const std::string_view page(text);
    if (page.find("：") == page.npos && self.reply_text_.find("：") == std::string::npos) return;
    std::string flat;
    size_t start = 0;
    for (size_t i = 0; i < self.text_pages_.size(); ++i) {
        if (i == self.page_) start = flat.size();
        for (char c : self.text_pages_[i]) if (c != '\n') flat += c;
    }
    if (start + page.size() - std::count(page.begin(), page.end(), '\n') > flat.size()) return;
    std::string marks(flat.size(), 0);
    for (size_t i = 0; i < flat.size();) {
        const auto next = xiaoban_text::NextCharacter(flat, i);
        const auto ch = std::string_view(flat).substr(i, next-i);
        if (ch == "：") {
            size_t j = i;
            for (int n = 0; j && n < 8; ++n) {
                size_t k = j-1;
                while (k && (static_cast<unsigned char>(flat[k]) & 0xc0) == 0x80) --k;
                auto prior = std::string_view(flat).substr(k,j-k);
                if (std::string_view("，。！？；：、”“《》）…").find(prior) != std::string_view::npos) break;
                j = k;
            }
            if (i-j <= 21) std::fill(marks.begin()+j, marks.begin()+next, 1);
        }
        i = next;
    }
    uint32_t index = 0;
    for (size_t i = 0; i < page.size();) {
        if (page[i] == '\n') { ++i; ++index; continue; }
        const auto first = i;
        const auto letter = index;
        const bool bold = marks[start];
        do {
            auto next = xiaoban_text::NextCharacter(page, i);
            start += next-i; i = next; ++index;
        } while (i < page.size() && page[i] != '\n' && marks[start] == bold);
        if (!bold) continue;
        lv_point_t pos{};
        lv_label_get_letter_pos(obj, letter, &pos);
        lv_area_t run = area;
        run.x1 += pos.x + 1; run.y1 += pos.y; run.x2 += 2;
        std::string part(page.substr(first, i-first));
        d.text = part.c_str(); d.text_local = 1; d.align = LV_TEXT_ALIGN_LEFT;
        lv_draw_label(layer, &d, &run);
    }
}

void XiaobanDisplay::DrawPage() {
    Visible(question_, view_ == View::Chat && !question_text_.empty());
    Visible(body_, view_ == View::Chat || view_ == View::Reader || view_ == View::Choice);
    Visible(heading_, view_ == View::Reading || view_ == View::Choice || view_ == View::Reader);
    Visible(tutor_canvas_, view_ == View::Reading);
    for (auto* button : option_buttons_) Visible(button, false);
    const size_t count = PageCount();
    const size_t page = count > 0 ? std::min(page_, count - 1) : 0;
    Visible(previous_, count > 1);
    Visible(next_, count > 1);
    Visible(page_label_, count > 1);
    if (count > 1) {
        char pages[32];
        std::snprintf(pages, sizeof(pages), "%u / %u", unsigned(page + 1), unsigned(count));
        Text(page_label_, pages);
        if (page == 0) lv_obj_add_state(previous_, LV_STATE_DISABLED);
        else lv_obj_remove_state(previous_, LV_STATE_DISABLED);
        if (page + 1 >= count) lv_obj_add_state(next_, LV_STATE_DISABLED);
        else lv_obj_remove_state(next_, LV_STATE_DISABLED);
    }
    const bool review = view_ == View::Reader && !reader_prompt_.empty();
    Visible(face_, !review);
    lv_obj_set_width(heading_, review ? 236 : 220);
    lv_obj_set_pos(heading_, review ? 62 : 70, review ? 52 : 81);
    lv_obj_set_style_text_line_space(heading_, review ? 2 : 0, 0);
    lv_obj_set_style_text_color(heading_, lv_color_hex(review ? kAccent : kMuted), 0);
    lv_obj_set_style_bg_color(heading_, lv_color_hex(kSoft), 0);
    lv_obj_set_style_bg_opa(heading_, review ? LV_OPA_COVER : LV_OPA_TRANSP, 0);
    lv_obj_set_style_radius(heading_, 9, 0);
    lv_obj_set_style_pad_ver(heading_, review ? 4 : 0, 0);
    lv_obj_set_pos(status_, 70, count > 1 ? 321 : 310);
    lv_obj_set_style_text_align(body_, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_width(body_, 244);
    lv_obj_set_height(body_, 158);
    lv_obj_set_style_text_font(body_, ReviewFont(font_puhui_20_4), 0);
    lv_obj_set_pos(body_, 58, 110);
    if (view_ == View::Chat) {
        const auto question_pages = Pages(question_text_, 204, 40);
        Text(question_, question_pages.empty() ? "" : question_pages.front().c_str());
        lv_obj_set_pos(question_, 72, 111);
        lv_obj_set_pos(body_, 58, question_text_.empty() ? 137 : 174);
        Text(body_, Wrapped(reply_text_, ReviewFont(font_puhui_20_4), 244).c_str());
    } else if (view_ == View::Reader) {
        Text(heading_, review ? reader_prompt_.c_str() : "阅读回答");
        if (review) {
            lv_obj_set_pos(body_, 48, reader_top_);
            lv_obj_set_size(body_, 264, 272 - reader_top_);
        }
        lv_obj_set_style_text_align(body_, LV_TEXT_ALIGN_LEFT, 0);
        Text(body_, text_pages_.empty() ? "" : text_pages_[page].c_str());
        LogBodyWrap(body_, "reader");
    } else if (view_ == View::Reading) {
        Text(heading_, english_figure_ ? "英语配图" : (math_figure_ ? "数学配图" : "请把下面的字读出来"));
    } else if (view_ == View::Choice && !stem_pages_.empty()) {
        Text(heading_, "选择题");
        const size_t last_stem = stem_pages_.size() - 1;
        lv_obj_set_style_text_font(body_, ReviewFont(font_puhui_16_4), 0);
        Text(body_, stem_pages_[std::min(page, last_stem)].c_str());
        LogBodyWrap(body_, "choice");
        if (page < last_stem) return;
        const size_t first = (page - last_stem) * choices_per_page_;
        const size_t displayed = choices_per_page_;
        for (size_t i = 0; i < displayed && first + i < options_.size(); ++i) {
            const auto& option = options_[first + i];
            const char letter[] = {option.letter, 0};
            auto* button = option_buttons_[i];
            lv_obj_set_size(button, compact_choice_ ? 116 : 230,
                            compact_choice_ ? 43 : displayed == 1 ? 73 : 49);
            lv_obj_set_pos(button, compact_choice_ ? 60 + int(i % 2) * 126 : 65,
                           177 + (compact_choice_ ? int(i / 2) * 49 : int(i) * 52));
            lv_obj_set_style_bg_color(button, lv_color_hex(option.letter == selected_option_ ?
                (feedback_ == "再想一想" ? 0xf0decb : 0xcce5d7) : kSoft), 0);
            lv_obj_align(option_letters_[i], LV_ALIGN_LEFT_MID, 10, 0);
            const int width = compact_choice_ ? 83 : 187;
            const auto* font = compact_choice_ ? ReviewFont(font_puhui_20_4) : ReviewFont(font_puhui_16_4);
            lv_obj_set_width(option_labels_[i], width);
            lv_obj_set_style_text_font(option_labels_[i], font, 0);
            Text(option_letters_[i], letter);
            Text(option_labels_[i], Wrapped(option.text, font, width).c_str());
            lv_obj_align(option_labels_[i], LV_ALIGN_LEFT_MID, 32, 0);
            Visible(button, true);
        }
    }
}

bool XiaobanDisplay::ParseChoice(const std::string& text) {
    std::vector<Option> parsed;
    size_t first = text.find('\n');
    if (first != std::string::npos) {
        for (size_t offset = first + 1; offset < text.size();) {
            const auto end = text.find('\n', offset);
            const auto line = text.substr(offset, end == std::string::npos ? end : end - offset);
            if (line.size() < 3 || parsed.size() >= 4 || line[0] != 'A' + parsed.size() ||
                (line[1] != ' ' && line[1] != '.' && line[1] != ')')) return false;
            const auto begin = line.find_first_not_of(" ", 2);
            if (begin == std::string::npos) return false;
            parsed.push_back({line[0], line.substr(begin)});
            if (end == std::string::npos) break;
            offset = end + 1;
        }
    } else {
        // Older voice services remove line breaks while stripping emoji from TTS captions.
        // Work backwards through the exact "A ", "B " … markers so letters in the stem stay intact.
        for (int size = 4; size >= 2 && parsed.empty(); --size) {
            std::array<size_t, 4> markers{};
            size_t right = text.size();
            bool valid = true;
            for (int i = size - 1; i >= 0; --i) {
                const char marker[] = {static_cast<char>('A' + i), ' ', 0};
                size_t found = text.rfind(marker, right);
                while (found != std::string::npos && found > 0 && found + 2 >= right) {
                    found = text.rfind(marker, found - 1);
                }
                if (found == std::string::npos || found == 0) {
                    valid = false;
                    break;
                }
                markers[i] = found;
                right = found;
            }
            if (!valid) continue;
            first = markers[0];
            for (int i = 0; i < size; ++i) {
                const size_t end = i + 1 == size ? text.size() : markers[i + 1];
                parsed.push_back({static_cast<char>('A' + i), text.substr(markers[i] + 2, end - markers[i] - 2)});
            }
        }
    }
    if (first == 0 || parsed.size() < 2) return false;
    const bool same = reply_text_ == text && text_view_ == View::Choice;
    if (!same) {
        selected_option_ = 0;
        page_ = 0;
    }
    reply_text_ = text;
    options_ = std::move(parsed);
    auto stem = text.substr(0, first);
    const auto inline_options = stem.find("A. ");
    if (inline_options != std::string::npos && stem.find("B. ", inline_options + 3) != std::string::npos) {
        stem.resize(inline_options);
    }
    stem_pages_ = Pages(stem, 244, 66, ReviewFont(font_puhui_16_4));
    compact_choice_ = std::all_of(options_.begin(), options_.end(), [](const Option& option) {
        return Height(option.text, ReviewFont(font_puhui_20_4), 83, 0) <= font_puhui_20_4.line_height;
    });
    const bool tall = std::any_of(options_.begin(), options_.end(), [](const Option& option) {
        return Height(option.text, ReviewFont(font_puhui_16_4), 187, 0) > 48;
    });
    choices_per_page_ = compact_choice_ ? 4 : tall ? 1 : 2;
    return true;
}

void XiaobanDisplay::SetChatMessage(const char* role, const char* content) {
    if (!scene_) {
        SpiLcdDisplay::SetChatMessage(role, content);
        return;
    }
    if (!content || !role || !Lock(3000)) return;
    if (!std::strcmp(role, "tutor_state")) {
        if (!std::strncmp(content, "daily:", 6)) {
            const char* caption = content + 6;
            Text(daily_, caption);
            Visible(daily_, *caption != 0);
            Visible(status_bar_, *caption == 0);
            lv_obj_set_y(daily_, 21);
            celebrate_until_ = !std::strcmp(caption, "本轮完成") ? esp_timer_get_time()/1000 + 2400 : 0;
            ESP_LOGI("XiaobanScene", "daily: %s", caption);
            Unlock();
            return;
        }
        thinking_ = !std::strcmp(content, "thinking");
        turn_until_ = !std::strcmp(content, "listening") ? 0 :
            esp_timer_get_time() / 1000 + (thinking_ ? 12000 : 2500);
        Unlock();
        return;
    }
    if (!std::strcmp(role,"user") && (view_ == View::Reader && !reader_prompt_.empty())) {
        Unlock();
        return;
    }
    if (std::strcmp(role,"user")) turn_until_ = 0;
    const bool tutor = std::strcmp(role, "tutor") == 0;
    const std::string_view sender(tutor ? "assistant" : role);
    const std::string text(content);
    if (sender == "system" && text.empty()) {
        card_visible_ = false;
        text_view_ = View::Idle;
        ShowView(View::Idle);
    } else if (sender == "user") {
        if (view_ == View::Choice || view_ == View::Reading) {
            if (view_ == View::Choice && !text.empty() && text.back() >= 'A' && text.back() <= 'D') {
                selected_option_ = text.back();
                DrawPage();
            }
        } else {
            question_text_ = text;
            reply_text_.clear();
            append_reply_ = false;
            page_pinned_ = false;
            text_view_ = View::Chat;
            ShowView(View::Chat);
        }
    } else if (!text.empty()) {
        tutor_caption_ = tutor;
        const bool is_feedback = ApplyFeedback(content);
        auto layout = sender == "assistant" && text.find("\u2028") != text.npos
            ? xiaoban_text::Review(text, [](std::string_view s, bool small) {
                return lv_text_get_width(std::string(s).c_str(), s.size(),
                    small ? ReviewFont(font_puhui_16_4) : ReviewFont(font_puhui_20_4), 0);
              }, font_puhui_16_4.line_height, font_puhui_20_4.line_height)
            : xiaoban_text::ReaderLayout{};
        if (!layout.pages.empty()) {
            if (reply_text_ != text || !page_pinned_) page_ = 0;
            if (reply_text_ != text) page_pinned_ = false;
            reply_text_ = text;
            append_reply_ = false;
            reader_prompt_ = std::move(layout.prompt);
            reader_top_ = layout.top;
            text_pages_ = std::move(layout.pages);
            text_view_ = View::Reader;
            ShowView(card_visible_ ? View::Reading : text_view_);
        } else if (ParseChoice(text)) {
            text_view_ = View::Choice;
            // A legacy reading payload can contain the original multiple-choice caption.
            // Keep an already fetched character card visible while its prompt is spoken.
            ShowView(card_visible_ ? View::Reading : View::Choice);
        } else if (is_feedback && (view_ == View::Reading || view_ == View::Choice)) {
            DrawPage();
        } else {
            const bool continuing = append_reply_ && text_view_ != View::Choice;
            if (!continuing) {
                reply_text_.clear();
                page_ = 0;
                page_pinned_ = false;
            }
            if (!reply_text_.empty()) reply_text_ += '\n';
            reply_text_ += text;
            append_reply_ = sender == "assistant";
            reader_prompt_.clear();
            text_pages_ = Pages(reply_text_, 244, 156);
            text_view_ = Height(reply_text_, ReviewFont(font_puhui_20_4), 244) > 105 ? View::Reader : View::Chat;
            if (text_view_ == View::Reader && continuing && !page_pinned_ && !text_pages_.empty()) {
                page_ = text_pages_.size() - 1;
            }
            ShowView(card_visible_ ? View::Reading : text_view_);
        }
    }
    Unlock();
}

bool XiaobanDisplay::ApplyFeedback(const char* text) {
    const std::string_view line(text);
    if (line.starts_with("答对了") || line.starts_with("对。") || line.starts_with("没错") ||
        line.starts_with("嗯，对了") || line.starts_with("读得准")) feedback_ = "答对了";
    else if (line.starts_with("我没听清") || line.starts_with("再试一次") ||
             line.starts_with("有点接近") || line.starts_with("我想再听清楚")) feedback_ = "再想一想";
    else return false;
    feedback_until_ = esp_timer_get_time() / 1000 + 2400;
    return true;
}

void XiaobanDisplay::SetEmotion(const char* emotion) {
    SpiLcdDisplay::SetEmotion(emotion);
    if (!scene_ || !Lock(3000)) return;
    const std::string_view name(emotion);
    happy_ = name == "happy" || name == "laughing" || name == "confident";
    UpdateFace();
    Unlock();
}

void XiaobanDisplay::ChangePage(int direction) {
    const int next = int(page_) + direction;
    if (next < 0 || size_t(next) >= PageCount()) return;
    page_ = size_t(next);
    page_pinned_ = true;
    DrawPage();
    ESP_LOGI(kTag, "round UI page %u/%u", unsigned(page_ + 1), unsigned(PageCount()));
}

void XiaobanDisplay::OnPager(lv_event_t* event) {
    auto& self = *static_cast<XiaobanDisplay*>(lv_event_get_user_data(event));
    self.ChangePage(lv_event_get_target_obj(event) == self.previous_ ? -1 : 1);
}

void XiaobanDisplay::OnOption(lv_event_t* event) {
    auto& self = *static_cast<XiaobanDisplay*>(lv_event_get_user_data(event));
    auto button = std::find(self.option_buttons_.begin(), self.option_buttons_.end(), lv_event_get_target_obj(event));
    if (button == self.option_buttons_.end() || lv_obj_has_flag(*button, LV_OBJ_FLAG_HIDDEN)) return;
    const auto index = size_t(button - self.option_buttons_.begin());
    self.SubmitOption(lv_label_get_text(self.option_letters_[index])[0]);
}

void XiaobanDisplay::SubmitOption(char letter) {
    if (drawer_open_ || view_ != View::Choice || Application::GetInstance().GetDeviceState() != kDeviceStateListening) return;
    if (selected_option_ && feedback_until_ > esp_timer_get_time() / 1000 && feedback_ != "再想一想") return;
    selected_option_ = letter;
    feedback_ = "已选 ";
    feedback_ += letter;
    feedback_until_ = esp_timer_get_time() / 1000 + 1500;
    DrawPage();
    Application::GetInstance().SubmitTutorChoice(letter);
}

bool XiaobanDisplay::EnsureTutorCanvas() {
    if (!scene_) return false;
    if (!tutor_canvas_) {
        tutor_buf_ = static_cast<uint16_t*>(heap_caps_malloc(kCardWidth * kCardHeight * sizeof(uint16_t),
                                                            MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
        if (!tutor_buf_) return false;
        tutor_canvas_ = lv_canvas_create(scene_);
        lv_canvas_set_buffer(tutor_canvas_, tutor_buf_, kCardWidth, kCardHeight, LV_COLOR_FORMAT_RGB565);
        lv_obj_set_pos(tutor_canvas_, (DISPLAY_WIDTH - kCardWidth) / 2, 111);
        lv_obj_add_flag(tutor_canvas_, LV_OBJ_FLAG_CLICKABLE);
        lv_obj_add_event_cb(tutor_canvas_, OnTutorCardLongPressed, LV_EVENT_LONG_PRESSED, this);
    }
    return true;
}

bool XiaobanDisplay::ShowEnglishFigure(const uint8_t* pixels) {
    static_assert(EnglishFigureBytes == kCardWidth * kCardHeight * sizeof(uint16_t));
    if (!EnsureTutorCanvas()) return false;
    std::copy_n(pixels, EnglishFigureBytes, reinterpret_cast<uint8_t*>(tutor_buf_));
    english_figure_ = true;
    math_figure_ = false;
    card_visible_ = true;
    ShowView(View::Reading);
    lv_obj_invalidate(tutor_canvas_);
    return true;
}

bool XiaobanDisplay::ShowTutorCard(const uint8_t* bits, const uint8_t* gray, bool math_figure) {
    if (!scene_) return false;
    const Rect occupied = Bounds(bits);
    if (!occupied.valid()) return false;
    if (!EnsureTutorCanvas()) return false;
    english_figure_ = false;
    int edge_pixels = 0;
    bool native_gray = false;
    std::fill_n(tutor_buf_, kCardWidth * kCardHeight, lv_color_to_u16(lv_color_hex(kPaper)));
    const Rect frame = math_figure ? Rect{} : ReadingFrame(bits, occupied);
    if (frame.valid()) {
        const Rect glyph = Bounds(bits, {frame.x0 + 4, frame.y0 + 4, frame.x1 - 4, frame.y1 - 4});
        if (glyph.valid()) {
            const bool has_context = occupied.x0 < frame.x0 || occupied.x1 > frame.x1;
            const int center = has_context ? 67 : 82;
            native_gray = gray != nullptr;
            edge_pixels = native_gray ? DrawReadingGlyph(tutor_buf_, gray, center)
                                      : Composite(tutor_buf_, bits, glyph, 137, 125, center);
            if (has_context) Composite(tutor_buf_, bits, occupied, 155, 30, 146);
        } else {
            edge_pixels = Composite(tutor_buf_, bits, occupied, 246, 160, 84);
        }
    } else {
        edge_pixels = Composite(tutor_buf_, bits, occupied, 246, 160, 84);
    }
    math_figure_ = math_figure;
    card_visible_ = true;
    ShowView(View::Reading);
    lv_obj_invalidate(tutor_canvas_);
    ESP_LOGI(kTag, "round UI glyph mask rendered single=%d edge_pixels=%d native_gray=%d",
             frame.valid(), edge_pixels, native_gray);
    return true;
}

void XiaobanDisplay::HideTutorCard() {
    if (!card_visible_) return;
    card_visible_ = false;
    ShowView(text_view_);
}

void XiaobanDisplay::PrepareTutorDebug() {
    // Invalidate the previous caption without blanking the visible scene.
    // The next card or TTS caption replaces it once its payload arrives.
    card_visible_ = false;
    text_view_ = View::Idle;
    reply_text_.clear();
    question_text_.clear();
    append_reply_ = false;
    page_pinned_ = false;
    selected_option_ = 0;
    feedback_.clear();
}

void XiaobanDisplay::OnTutorCardLongPressed(lv_event_t* event) {
    auto& self = *static_cast<XiaobanDisplay*>(lv_event_get_user_data(event));
    self.HideTutorCard();
}
