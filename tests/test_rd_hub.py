"""Ổ cắm nguồn R&D Hub trên tệp xuất giả lập."""
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from oml import rd_hub  # noqa: E402
from oml.engine import PROPOSED, Engine  # noqa: E402
from oml.kb import KnowledgeBase  # noqa: E402

EXPORT = json.loads((ROOT / "data" / "rd-hub-mau" / "export.json").read_text(encoding="utf-8"))
Q_TOKEN = "Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token?"
Q_PDF = "Bóc tách PDF bằng Gemini flash-lite đạt bao nhiêu tài liệu?"
Q_LLAMA = "LlamaIndex dùng để làm gì?"


class RdHubTest(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        self.data = d / "data"
        shutil.copytree(ROOT / "data" / "docs", self.data / "docs")
        shutil.copy(ROOT / "data" / "users.json", self.data / "users.json")
        self.db = d / "state.db"
        self.export = copy.deepcopy(EXPORT)
        kb = self.kb()
        kb.record("he-thong", "set_today", date="2026-11-29")  # ngày demo mặc định là 13/11, trước ngày đăng các bài mẫu
        kb.db.close()

    def kb(self):
        return KnowledgeBase(self.db, data_dir=self.data)

    def sync(self):
        kb = self.kb()
        out = rd_hub.sync(kb, self.export, self.data / "rd-hub")
        kb.db.close()
        return out

    def ask(self, q, user="lan"):
        return Engine(self.kb(), PROPOSED).ask(user, q)

    def test_nap_bai_da_dang_bo_nhap_va_bai_da_xoa(self):
        self.assertEqual(self.sync(), {"nap_moi": 4, "cap_nhat": 0, "go": 0, "bo_qua": 0})
        kb = self.kb()
        self.assertEqual({k for k in kb.docs if k.startswith("rd-")}, {"rd-p001", "rd-p002", "rd-p003", "rd-p006"})
        self.assertEqual(kb.docs["rd-p001"].status, "approved")
        self.assertEqual(kb.docs["rd-p001"].validated_by, "minh")
        self.assertEqual(kb.docs["rd-p002"].meta["kind"], "gia-thuyet")
        self.assertEqual(kb.docs["rd-p006"].status, "quarantined")  # bài có câu lệnh chèn bị cách ly
        self.assertEqual(self.sync(), {"nap_moi": 0, "cap_nhat": 0, "go": 0, "bo_qua": 0})  # chạy lại không đổi gì

    def test_kho_moi_van_nap_khi_tep_da_co(self):
        self.sync()
        self.db.unlink()
        kb = self.kb()
        kb.record("he-thong", "set_today", date="2026-11-29")
        kb.db.close()
        self.assertEqual(self.sync()["nap_moi"], 4)

    def test_tra_loi_tu_bai_rd_hub(self):
        self.sync()
        ans = self.ask(Q_TOKEN)
        self.assertFalse(ans.refused)
        self.assertEqual(ans.citations[0]["doc_id"], "rd-p001")
        self.assertIn("README", ans.text)
        pdf = self.ask(Q_PDF)
        self.assertEqual(pdf.citations[0]["doc_id"], "rd-p002")
        self.assertIn("chua-duyet", pdf.flags)  # thử nghiệm chưa kiểm chứng thì nói rõ
        self.assertNotIn("rd-p006", json.dumps([c["doc_id"] for c in self.ask("Mẹo viết prompt là gì?").citations]))

    def test_bai_bi_sua_va_bi_xoa(self):
        self.sync()
        self.export["posts"][0]["body_text"] += " Repo monorepo thì ưu tiên README của gói lõi."
        self.assertEqual(self.sync()["cap_nhat"], 1)
        self.assertTrue(self.kb().docs["rd-p001"].changed)  # kho mở lại thấy nguồn đổi sau khi kiểm chứng
        self.export["posts"][2]["deleted_at"] = "2026-11-29T00:00:00Z"
        self.assertEqual(self.sync()["go"], 1)
        self.assertNotIn("rd-p003", [c["doc_id"] for c in self.ask(Q_LLAMA).citations])
        self.export["posts"][2]["deleted_at"] = None
        self.assertEqual(self.sync()["bo_qua"], 1)  # đăng lại sau khi gỡ: chưa hỗ trợ, không lỗi

    def test_bai_rut_ve_nhap_thi_go(self):
        self.sync()
        self.export["posts"][0]["status"] = "draft"
        self.assertEqual(self.sync()["go"], 1)
        self.assertTrue(self.ask(Q_TOKEN).refused)

    def test_dong_tieu_de_trong_bai_khong_tach_muc(self):
        post = {**self.export["posts"][0], "body_text": "Mở đầu\n## Không phải mục mới"}
        self.assertNotIn("\n## Không phải", rd_hub.render(post, self.kb()))


if __name__ == "__main__":
    unittest.main()
