"""Check the actual LVGL rectangles against the round panel's estimated touch area."""
import re
import unittest
from itertools import combinations, product
from pathlib import Path


SOURCE = (Path(__file__).resolve().parents[1] /
          "firmware/xiaozhi_tutor/boards/xiaoban_wifi_setup.cc").read_text(encoding="utf-8")
CENTER = 180
RADIUS = 140


def geometry(pattern):
    match = re.search(pattern, SOURCE)
    if not match:
        raise AssertionError(f"Could not locate control: {pattern}")
    return tuple(map(int, match.groups()))


def controls(section, **flags):
    """Resolve the simple conditional positions in Button() and Key(' ', ...)."""
    calls = r"(?:Button\((?:keypad_|parent), [^,\n]+|Key\(' '), (.+?)(?:, \[\]|\);)"
    for args in re.findall(calls, section):
        for flag, value in flags.items():
            args = re.sub(rf"{flag} \? (\d+) : (\d+)", r"\1" if value else r"\2", args)
        yield tuple(map(int, args.split(",")))


class TouchLayout(unittest.TestCase):
    def check_controls(self, boxes):
        for box in boxes:
            x, y, width, height = box
            self.assertGreater(min(width, height), 0)
            for a, b in product((x, x + width), (y, y + height)):
                self.assertLessEqual((a - CENTER)**2 + (b - CENTER)**2, RADIUS**2, box)
        for (x, y, w, h), (u, v, p, q) in combinations(boxes, 2):
            self.assertTrue(x + w <= u or u + p <= x or y + h <= v or v + q <= y,
                            f"overlap at {(x, y)} and {(u, v)}")

    def test_network_list(self):
        section = SOURCE.split("void Networks(")[1].split("void Retry(")[0]
        viewport = geometry(r"set_pos\(list, (\d+), (\d+)\);\s*lv_obj_set_size\(list, (\d+), (\d+)\)")
        row_width, row_height = geometry(r"Button\(list, name.c_str\(\), 0, 0, (\d+), (\d+),")
        self.assertLessEqual(row_width, viewport[2])
        self.assertLessEqual(row_height, viewport[3])
        for saved in (False, True):
            footer = list(controls(section, saved_=saved))
            self.assertEqual(len(footer), 2)
            self.check_controls([viewport, *footer[:1 + saved]])

    def test_keyboard(self):
        section = SOURCE.split("void Password(")[1].split("void Key(")[0]
        header = list(controls(section))
        self.assertEqual(len(header), 3)
        header.append(geometry(r"set_pos\(input_, (\d+), (\d+)\);\s*lv_obj_set_size\(input_, (\d+), (\d+)\)"))
        dx, dy = geometry(r"set_pos\(keypad_, (\d+), (\d+)\)")
        for numeric, name in enumerate(("letters", "numbers_and_symbols")):
            with self.subTest(name=name):
                rows = SOURCE.split(f"Row {name}[] = ")[1].split("};")[0]
                keys = []
                chars = ""
                for row, *dims in re.findall(r'\{"([^"]+)", (\d+), (\d+), (\d+), (\d+)\}', rows):
                    x, y, w, h = map(int, dims)
                    chars += row
                    for i in range(len(row)):
                        start = w * i // len(row)
                        end = w * (i + 1) // len(row)
                        keys.append((x + start, y, end - start - 2, h))
                expected = "0123456789!@#$%&*-_.+?" if numeric else "abcdefghijklmnopqrstuvwxyz"
                self.assertCountEqual(chars, expected)
                draw = SOURCE.split("void DrawKeys()")[1].split("XiaobanDisplay* display_;")[0]
                footer = list(controls(draw, numeric_=numeric))
                self.assertEqual(len(footer), 4)
                keys.extend(footer[numeric:])
                self.check_controls(header + [(x + dx, y + dy, w, h) for x, y, w, h in keys])


if __name__ == "__main__":
    unittest.main()
