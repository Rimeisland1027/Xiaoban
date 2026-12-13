#pragma once
#include <string>

namespace xiaoban_lan {
std::string Host();
void Reset();
void Poll();
void Report(bool online, int ms);
std::string Status();
}
