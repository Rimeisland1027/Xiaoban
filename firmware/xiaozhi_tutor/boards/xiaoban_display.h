#pragma once

#include <functional>
#include <array>
#include <string>
#include <vector>

#include "display/lcd_display.h"
#include "cst816_touch.h"

/* 小伴圆屏：在小智 LcdDisplay 之上加“顶部下滑抽屉”（WiFi 配网 / 关机） */
class XiaobanDisplay : public SpiLcdDisplay {
public:
    XiaobanDisplay(esp_lcd_panel_io_handle_t panel_io, esp_lcd_panel_handle_t panel,
                   int width, int height, int offset_x, int offset_y,
                   bool mirror_x, bool mirror_y, bool swap_xy,
                   DisplayFonts fonts);

    /* 绑定触摸后启动手势轮询（由板级在构造完成后调用） */
    void StartTouch(Cst816Touch* touch, std::function<void()> on_wifi);
    void InitDrawer();
    // Both modal screens consume touch before the home/review gestures.
    lv_obj_t* CreateModal();
    void CloseModal();

    // The server bitmap is treated as a glyph mask on the existing scene.
    static constexpr int EnglishFigureBytes = 260 * 170 * 2;
    bool ShowEnglishFigure(const uint8_t* pixels);
    bool ShowTutorCard(const uint8_t* bits, const uint8_t* gray, bool math_figure);
    void HideTutorCard();
    void PrepareTutorDebug();
    void SetChatMessage(const char* role, const char* content) override;
    void SetEmotion(const char* emotion) override;

protected:
    void SetupUI() override;

private:
    void BuildDrawer();
    void OpenDrawer(bool open);
    static void OnWifiClicked(lv_event_t* e);
    static void OnPowerClicked(lv_event_t* e);
    static void OnTutorCardLongPressed(lv_event_t* e);
    static void TickScene(lv_timer_t* timer);
    static void ApplyFacePose(void* context, int32_t value);
    static void OnPager(lv_event_t* event);
    static void OnOption(lv_event_t* event);

    enum class View { Idle, Chat, Reader, Choice, Reading };
    struct Option { char letter; std::string text; };
    void BuildScene();
    void ShowView(View view);
    void DrawPage();
    static void DrawEmphasis(lv_event_t* e);
    int64_t turn_until_ = 0;
    bool thinking_ = false;
    bool tutor_caption_ = false;
    void ChangePage(int direction);
    void UpdateFace();
    bool ApplyFeedback(const char* text);
    void SubmitOption(char letter);
    bool ParseChoice(const std::string& text);
    size_t PageCount() const;

    Cst816Touch* touch_ = nullptr;
    std::function<void()> on_wifi_;
    lv_obj_t* drawer_ = nullptr;
    lv_obj_t* network_label_ = nullptr;
    int64_t network_refresh_ = 0;
    lv_obj_t* modal_ = nullptr;
    bool drawer_open_ = false;
    bool was_pressed_ = false;
    int start_x_ = 0;
    int start_y_ = 0;
    int last_x_ = 0;
    int last_y_ = 0;
    lv_obj_t* scene_ = nullptr;
    lv_obj_t* face_ = nullptr;
    std::array<lv_obj_t*, 2> eyes_{};
    lv_obj_t* mouth_ = nullptr;
    lv_obj_t* heading_ = nullptr;
    lv_obj_t* daily_ = nullptr;
    int64_t celebrate_until_ = 0;
    lv_obj_t* status_ = nullptr;
    lv_obj_t* question_ = nullptr;
    lv_obj_t* body_ = nullptr;
    lv_obj_t* page_label_ = nullptr;
    lv_obj_t* previous_ = nullptr;
    lv_obj_t* next_ = nullptr;
    std::array<lv_obj_t*, 4> option_buttons_{};
    std::array<lv_obj_t*, 4> option_labels_{};
    std::array<lv_obj_t*, 4> option_letters_{};
    lv_obj_t* tutor_canvas_ = nullptr;
    uint16_t* tutor_buf_ = nullptr;
    View view_ = View::Idle;
    View text_view_ = View::Idle;
    std::vector<Option> options_;
    std::vector<std::string> stem_pages_;
    std::string reader_prompt_;
    int reader_top_ = 0;
    std::vector<std::string> text_pages_;
    std::string question_text_;
    std::string reply_text_;
    std::string feedback_;
    size_t page_ = 0;
    int last_state_ = -1;
    int face_pose_ = 0;
    int face_target_ = 0;
    int64_t feedback_until_ = 0;
    bool card_visible_ = false;
    bool EnsureTutorCanvas();
    bool english_figure_ = false;
    bool math_figure_ = false;
    bool compact_choice_ = false;
    size_t choices_per_page_ = 2;
    bool page_pinned_ = false;
    bool append_reply_ = false;
    bool happy_ = false;
    char selected_option_ = 0;
    static void IndevRead(lv_indev_t* indev, lv_indev_data_t* data);
};
