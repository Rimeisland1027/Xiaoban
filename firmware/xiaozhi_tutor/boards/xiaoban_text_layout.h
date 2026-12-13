#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace xiaoban_text {

inline size_t NextCharacter(std::string_view text, size_t pos) {
    do {
        ++pos;
    } while (pos < text.size() && (static_cast<unsigned char>(text[pos]) & 0xc0) == 0x80);
    return pos;
}

inline bool Space(char ch) {
    return ch == ' ' || ch == '\t' || ch == '\r';
}

inline bool WordCharacter(std::string_view ch) {
    if (ch.size() != 1) return false;
    const char c = ch.front();
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
           (c >= '0' && c <= '9') || c == '\'' || c == '-' || c == '_';
}

template <typename Measure>
std::vector<std::string> WrapLines(std::string_view text, int width, Measure measure) {
    constexpr std::string_view cannot_start = "，。？！、；：）】》」』〕〉〗’”…,.!?;:)]}";
    constexpr std::string_view cannot_end = "（【《「『〔〈〖‘“([{";
    std::vector<std::string> lines;
    for (size_t start = 0; start < text.size();) {
        const size_t newline = text.find('\n', start);
        const size_t end = newline == text.npos ? text.size() : newline;
        const size_t first_line = lines.size();
        while (start < end) {
            while (start < end && Space(text[start])) ++start;
            if (start == end) break;

            size_t fitted = start, legal = start, preferred = start;
            std::string_view previous;
            size_t visible_end = start;
            for (size_t pos = start; pos < end;) {
                const size_t next = NextCharacter(text, pos);
                const auto ch = text.substr(pos, next - pos);
                if (!Space(ch.front())) {
                    if (fitted != start && measure(text.substr(start, next - start)) > width) break;
                    previous = ch;
                    visible_end = next;
                }
                fitted = next;
                size_t following = next;
                while (following < end && Space(text[following])) ++following;
                const auto next_ch = following < end
                    ? text.substr(following, NextCharacter(text, following) - following)
                    : std::string_view{};
                if (following == end || (cannot_end.find(previous) == text.npos &&
                                         cannot_start.find(next_ch) == text.npos)) {
                    legal = visible_end;
                    if (next != following || Space(ch.front()) ||
                        !WordCharacter(ch) || !WordCharacter(next_ch)) {
                        preferred = visible_end;
                    }
                }
                pos = next;
            }
            // Split a word only when no whole-word break fits. Always advance on narrow fields.
            size_t cut = preferred != start ? preferred : legal != start ? legal : fitted;
            while (cut > start && Space(text[cut - 1])) --cut;
            lines.emplace_back(text.substr(start, cut - start));
            start = cut;
        }
        if (lines.size() == first_line) lines.emplace_back();
        start = end + 1;
        if (newline != text.npos && start == text.size()) lines.emplace_back();
    }
    return lines;
}

inline std::string JoinLines(const std::vector<std::string>& lines, size_t first, size_t end) {
    std::string text;
    for (size_t i = first; i < end; ++i) {
        if (i != first) text += '\n';
        text += lines[i];
    }
    return text;
}

}  // namespace xiaoban_text
