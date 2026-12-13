#pragma once
#include "xiaoban_text_layout.h"
#include <algorithm>

namespace xiaoban_text {
struct ReaderLayout {
    std::string prompt;
    int top = 0;
    std::vector<std::string> pages;
};

// U+2028 survives the speech service's removal of ordinary line breaks.
template<class Measure>
ReaderLayout Review(std::string text, Measure measure, int small = 20, int large = 24) {
    constexpr std::string_view sep = "\u2028";
    size_t pos = 0;
    while ((pos = text.find(sep, pos)) != text.npos) text.replace(pos++, sep.size(), "\n");
    const auto split = text.rfind('\n');
    if (split == text.npos || !split || split + 1 == text.size()) return {};
    const auto question = WrapLines(text.substr(split + 1), 224, [&](auto s){return measure(s, true);});
    if (question.empty() || question.size() > 4) return {};
    ReaderLayout result;
    result.prompt = JoinLines(question, 0, question.size());
    result.top = 68 + question.size() * (small + 2);
    const size_t rows = std::max(1, (275 - result.top) / (large + 3));
    text.resize(split);
    auto add = [&](const std::string& section) {
        auto lines = WrapLines(section, 260, [&](auto s){return measure(s, false);});
        for (size_t i = 0; i < lines.size();) {
            const auto remaining = lines.size() - i;
            const auto count = (remaining + rows - 1) / rows;
            const auto end = i + (remaining + count - 1) / count;
            result.pages.push_back(JoinLines(lines, i, end));
            i = end;
        }
    };
    auto titles = text.find("\n小标题：");
    if (titles == text.npos) add(text);
    else {
        add(text.substr(0, titles));
        auto list = text.substr(titles + 1);
        list.insert(std::string("小标题：").size(), "\n");
        for (size_t i = 0; (i = list.find("；", i)) != list.npos;) {
            i += std::string("；").size();
            list.insert(i++, "\n");
        }
        add(list);
    }
    return result;
}
}
