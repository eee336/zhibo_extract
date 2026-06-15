import unittest

from zhibo_extract.douyin import has_end_marker, has_live_signal
from zhibo_extract.text_utils import normalize_lines, slugify, unique_new_lines


class TextUtilsTest(unittest.TestCase):
    def test_slugify_keeps_chinese_and_ascii(self):
        self.assertEqual(slugify(" 主播 A! "), "主播-a")

    def test_normalize_lines_removes_noise_and_collapses_spaces(self):
        self.assertEqual(normalize_lines("首页\n  今日   福利  \n\n关注"), ["今日 福利"])

    def test_unique_new_lines_dedupes_by_content(self):
        seen = set()
        self.assertEqual(unique_new_lines(["a", "a", "b"], seen, 10), ["a", "b"])
        self.assertEqual(unique_new_lines(["a", "c"], seen, 10), ["c"])

    def test_live_and_end_markers(self):
        self.assertTrue(has_live_signal("主播正在直播，点击进入直播间"))
        self.assertTrue(has_end_marker("本场直播已结束，去看看其他直播"))


if __name__ == "__main__":
    unittest.main()
