#pragma once

namespace tutor_glyph {
inline constexpr int kWidth = 144;
inline constexpr int kHeight = 128;
inline constexpr int kMaskBytes = kWidth * kHeight / 2;
inline constexpr char kMagic[] = "XBA4";
inline constexpr int kMagicBytes = sizeof(kMagic) - 1;
}  // namespace tutor_glyph
