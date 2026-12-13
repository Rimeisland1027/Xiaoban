#pragma once

class XiaobanDisplay;

/* 轮询 rimeisland.club/xiaoban/api/display.json：
 * - card=1 时下载 360x360 1bit 字卡并显示（拼音 + 田字格生字）
 * - 复习由服务端收到“开始复习”口令后启动
 */
class TutorFeed {
public:
    static void Start(XiaobanDisplay* display);
};
