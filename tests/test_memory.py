"""Memory của harness tách khỏi Second Brain: chép nội dung thì cũ và rò rỉ, con trỏ thì không; memory tách theo người."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import demo_memory  # noqa: E402
from oml.engine import PROPOSED, Engine  # noqa: E402
from oml.kb import DATA, KnowledgeBase  # noqa: E402
from oml.memory import COPY, POINTER, Memory  # noqa: E402

PROJECT = "Dự án X đang ở giai đoạn nào?"


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(DATA / "docs", self.tmp / "docs")
        shutil.copytree(DATA / "incoming", self.tmp / "incoming")
        shutil.copy(DATA / "users.json", self.tmp / "users.json")
        self.kb = KnowledgeBase(self.tmp / "t.db", data_dir=self.tmp)
        engine = Engine(self.kb, PROPOSED)
        self.copy, self.pointer = Memory(engine, COPY), Memory(engine, POINTER)

    def tearDown(self):
        self.kb.db.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def both(self, user, q):
        return self.copy.ask(user, q), self.pointer.ask(user, q)

    def test_ban_moi_thay_ban_cu(self):
        self.both("lan", demo_memory.FREEZE)
        self.kb.record("thao", "capture", path="incoming/qt-phat-hanh-v2.md")
        (c, c_mem), (p, p_mem) = self.both("lan", demo_memory.FREEZE_AGAIN)
        self.assertTrue(c_mem)
        self.assertIn("15 giờ", c.text)  # bản chép còn V1
        self.assertFalse(p_mem)
        self.assertIn("14 giờ", p.text)
        self.assertNotIn("15 giờ", p.text)

    def test_thu_hoi_quyen(self):
        self.both("an", PROJECT)
        self.kb.record("minh", "revoke_share", user="an", doc="du-an-x")
        (c, _), (p, _) = self.both("an", PROJECT)
        self.assertIn("thử nghiệm nội bộ", c.text)  # bản chép rò rỉ
        self.assertTrue(p.refused)

    def test_chep_noi_dung_tach_theo_nguoi(self):
        self.assertFalse(self.copy.ask("minh", PROJECT)[0].refused)
        ans, from_memory = self.copy.ask("lan", PROJECT)
        self.assertFalse(from_memory)
        self.assertTrue(ans.refused)

    def test_con_tro_tach_theo_nguoi(self):
        self.assertFalse(self.pointer.ask("minh", PROJECT)[0].refused)
        self.assertTrue(self.pointer.ask("lan", PROJECT)[0].refused)
        self.assertEqual(self.pointer.notes.get("lan", []), [])

    def test_trang_demo_khop_ket_qua_that(self):
        steps = demo_memory.build()  # build() tự assert từng nhận xét đúng/sai
        self.assertEqual(len(steps), len(demo_memory.STEPS))


if __name__ == "__main__":
    unittest.main()
