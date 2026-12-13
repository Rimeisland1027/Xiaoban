#pragma once

class XiaobanDisplay;

class XiaobanWifiSetup {
public:
    static bool HasSavedNetwork();
    static void Run(XiaobanDisplay* display);
};
