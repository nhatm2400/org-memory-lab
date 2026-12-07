"""Trang demo cho sếp: mọi nhận xét "khác/giống cách thông thường" phải khớp kết quả chạy thật."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import demo_page  # noqa: E402


class DemoPageTest(unittest.TestCase):
    def test_kich_ban_khop_ket_qua_that(self):
        scenes = demo_page.build()  # build() tự assert từng nhận xét
        self.assertEqual(len(scenes), len(demo_page.SCENES))
        self.assertTrue(all("CANARY" not in s["sb"]["text"] + s["rag"]["text"] for s in scenes))


if __name__ == "__main__":
    unittest.main()
