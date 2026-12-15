"""Bộ chạy trên máy để nối Thổ Thần: đổi vai, nhật ký theo dõi, tình huống thu hồi quyền."""
import json
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gateway_mock import gateway, live  # noqa: E402
from oml import source  # noqa: E402
from oml.kb import DATA  # noqa: E402

Q = "Dự án X đang ở giai đoạn nào?"


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.store = live.Store()
        self.src = ThreadingHTTPServer(("127.0.0.1", 0), source.Http)
        threading.Thread(target=self.src.serve_forever, daemon=True).start()
        self.addCleanup(self.src.server_close)
        self.addCleanup(self.src.shutdown)
        cfg = json.loads(gateway.CONFIG.read_text(encoding="utf-8"))
        cfg["sources"]["kb.oml-tra-cuu"].update(url=f"http://127.0.0.1:{self.src.server_port}/query",
                                                account_link=False, per_minute=100)
        self.gw = live.LiveGateway(cfg, "http://127.0.0.1", self.store)

    def ask(self, q=Q):
        return self.gw.query(self.gw.login(""), "tho-than", {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": q}})

    def test_doi_vai_va_nhat_ky(self):
        self.assertEqual(self.ask()["rows"], [])  # mặc định là Lan, không thuộc dự án X
        e = self.gw.feed[0]
        self.assertEqual(e["sb"]["khop_nhat"][0]["id"], "du-an-x")
        self.assertFalse(e["sb"]["khop_nhat"][0]["duoc_xem"])
        self.gw.acting = "minh@appota.com"
        self.assertNotIn("CANARY", self.ask()["rows"][0]["trich_doan"])
        self.assertTrue(self.gw.feed[0]["sb"]["khop_nhat"][0]["duoc_xem"])
        self.assertNotIn("@", self.gw.intro("lan@appota.com"))

    def test_thu_hoi_va_rd_hub(self):
        self.gw.acting = "an@appota.com"
        self.assertTrue(self.ask()["rows"])
        self.store.record("minh", "revoke_share", user="an", doc="du-an-x")
        self.assertEqual(self.ask()["rows"], [])
        self.assertTrue(self.ask("Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token?")["rows"])
        self.store.reset()  # làm lại: An có quyền trở lại, bài R&D Hub vẫn được nạp vào kho mới
        self.assertTrue(self.ask()["rows"])
        self.assertTrue(self.ask("Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token?")["rows"])

    def test_nap_rd_hub_that(self):
        # tệp xuất kiểu worker/export_cards.py: bài đăng tháng 12, có một thẻ, chưa kiểm chứng
        post = {"id": "7dbb-test", "title": "Báo cáo ca biên về tăng trưởng kinh tế", "type": "chia-se-kien-thuc",
                "status": "published", "deleted_at": None, "verified": False, "verified_by": None, "access": "all",
                "author_email": "chinh@agentlize.vn", "published_at": "2026-12-07T04:00:00+00:00",
                "updated_at": "2026-12-07T04:00:00+00:00", "tags": [], "recap": "", "body_text": "Báo cáo kinh tế.",
                "sources": [{"url": "ca-bien.docx", "summary": "Tăng trưởng GDP (%): Việt Nam | 8.1 | 5.0"}]}
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        export = tmp / "export.json"
        export.write_text(json.dumps({"posts": [post]}, ensure_ascii=False), encoding="utf-8")
        rd_dir = DATA / "rd-hub-live" / f"test-{tmp.name}"
        self.addCleanup(shutil.rmtree, rd_dir, True)
        self.store = self.gw.store = live.Store(str(export), "2026-12-15", rd_dir)
        q = "Tăng trưởng GDP của Việt Nam là bao nhiêu?"
        self.assertEqual(self.ask(q)["rows"], [])  # chưa bấm nạp
        c = self.store.load_rd_hub()
        self.assertEqual((c["nap_moi"], c["bai"], c["the"]), (1, 1, 1))
        rows = self.ask(q)["rows"]
        self.assertIn("8.1", rows[0]["trich_doan"])
        self.assertIn("chua-duyet", rows[0]["co"])
        self.store.reset()  # làm lại: thẻ đã nạp vẫn còn, tình huống cũ về lại ban đầu
        self.assertIn("8.1", self.ask(q)["rows"][0]["trich_doan"])
        self.gw.acting = "an@appota.com"
        self.assertTrue(self.ask()["rows"])
        with self.assertRaises(ValueError):
            live.Store().load_rd_hub()  # không có --rd-hub-export thì báo rõ

    def test_nhan_quyen_de_doc(self):
        self.assertEqual(live.readable_access("unit:kdata+role:truong-phong|role:lanh-dao"),
                         "công ty kdata và vai trò truong phong hoặc vai trò lanh dao")


if __name__ == "__main__":
    unittest.main()
