"""Kiểm hợp đồng giữa Thổ Thần, AgentLize Gateway và nguồn Second Brain.

Mặc định chạy trên Gateway giả và nguồn chạy trong tiến trình test.
Khi có Gateway thật: đặt OML_GATEWAY_URL (địa chỉ /mcp) và OML_GATEWAY_HEADERS (JSON các header đăng nhập),
nhóm ContractTest chạy lại y nguyên trên Gateway thật; các test chỉ dành cho bản giả sẽ bị bỏ qua.
"""
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gateway_mock import gateway  # noqa: E402
from oml import source  # noqa: E402

REAL = os.environ.get("OML_GATEWAY_URL")
ALLOWED_Q = "Đại lý được chiết khấu bao nhiêu phần trăm?"     # vy được xem, khoa thì không
ROW_KEYS = {"trich_doan", "nguon", "muc", "loai", "hieu_luc", "phu_trach", "phu_trach_truoc", "duyet_boi", "co"}


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def post(url, body, headers=None):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


class Stack:
    """Nguồn và Gateway giả chạy trong tiến trình test."""

    def __init__(self, per_minute=10, account_link=True):
        source.Http.db_path = ":memory:"
        self.src = serve(source.Http)
        cfg = json.loads(gateway.CONFIG.read_text(encoding="utf-8"))
        cfg["sources"]["kb.oml-tra-cuu"].update(url=f"http://127.0.0.1:{self.src.server_port}/query",
                                                per_minute=per_minute, account_link=account_link)
        gateway.Http.gateway = gateway.Gateway(cfg, "http://gw.test")
        self.gw = serve(gateway.Http)
        self.url = f"http://127.0.0.1:{self.gw.server_port}/mcp"

    def stop(self):
        for srv in (self.gw, self.src):
            srv.shutdown()
            srv.server_close()

    def call(self, email, args, client="tho-than"):
        code, out = post(self.url, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                    "params": {"name": "source_query", "arguments": args}},
                         {"X-Mock-Lark-User": email, "X-Mock-Client": client})
        assert code == 200, (code, out)
        return out["result"]["structuredContent"]

    def link(self, out):
        token = out["link_url"].split("token=")[1]
        return gateway.Http.gateway.link(token)


def ask(q):
    return {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": q}}


class ContractTest(unittest.TestCase):
    """Hình dạng câu trả lời mà skill dựa vào; chạy được trên cả Gateway giả và Gateway thật."""

    @classmethod
    def setUpClass(cls):
        if REAL:
            cls.url, cls.headers = REAL, json.loads(os.environ.get("OML_GATEWAY_HEADERS", "{}"))
        else:
            cls.stack = Stack(account_link=False)
            cls.url, cls.headers = cls.stack.url, {"X-Mock-Lark-User": "vy@appota.com"}

    @classmethod
    def tearDownClass(cls):
        if not REAL:
            cls.stack.stop()

    def rpc(self, method, params=None):
        code, out = post(self.url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, self.headers)
        self.assertEqual(code, 200, out)
        return out["result"]

    def test_co_tool_source_query(self):
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "test", "version": "0"}})
        names = [t["name"] for t in self.rpc("tools/list")["tools"]]
        self.assertIn("source_query", names)

    def test_hinh_dang_ket_qua(self):
        res = self.rpc("tools/call", {"name": "source_query", "arguments": ask(ALLOWED_Q)})
        out = json.loads(res["content"][0]["text"])
        self.assertIn(out["status"], {"ok", "needs_account_link", "denied", "rate_limited", "error"})
        if out["status"] == "needs_account_link":
            self.assertTrue(out["link_url"].startswith("http"))
        if out["status"] == "ok":
            self.assertEqual(out["source"], "kb.oml-tra-cuu")
            for row in out["rows"]:
                self.assertEqual(set(row), ROW_KEYS)
            if not out["rows"]:
                self.assertEqual(out["ly_do"], "khong-co-trong-pham-vi")


@unittest.skipIf(REAL, "chỉ chạy trên Gateway giả")
class MockFlowTest(unittest.TestCase):
    def setUp(self):
        self.stack = Stack(per_minute=3)
        self.addCleanup(self.stack.stop)

    def linked_call(self, email, args, **kw):
        out = self.stack.call(email, args, **kw)
        if out["status"] == "needs_account_link":
            self.assertTrue(self.stack.link(out))
            out = self.stack.call(email, args, **kw)
        return out

    def test_lan_dau_phai_lien_ket_roi_moi_doc_duoc(self):
        out = self.stack.call("vy@appota.com", ask(ALLOWED_Q))
        self.assertEqual(out["status"], "needs_account_link")
        self.assertTrue(out["link_url"].startswith("http://gw.test/link?token="))
        self.assertTrue(self.stack.link(out))
        self.assertFalse(self.stack.link(out))  # link chỉ dùng một lần
        out = self.stack.call("vy@appota.com", ask(ALLOWED_Q))
        self.assertEqual(out["status"], "ok")
        self.assertIn("8%", out["rows"][0]["trich_doan"])

    def test_lien_ket_cua_nguoi_nay_khong_dung_cho_nguoi_khac(self):
        self.linked_call("vy@appota.com", ask(ALLOWED_Q))
        self.assertEqual(self.stack.call("khoa@appota.com", ask(ALLOWED_Q))["status"], "needs_account_link")

    def test_nguon_loc_theo_danh_tinh_gateway_gui(self):
        out = self.linked_call("khoa@appota.com", ask(ALLOWED_Q))
        self.assertEqual((out["status"], out["rows"], out["ly_do"]), ("ok", [], "khong-co-trong-pham-vi"))

    def test_khong_doi_danh_tinh_qua_bo_loc(self):
        out = self.linked_call("khoa@appota.com", {"source": "kb.oml-tra-cuu",
                                                   "filters": {"cau_hoi": ALLOWED_Q, "email": "vy@appota.com", "user": "vy"}})
        self.assertEqual(out["rows"], [])

    def test_ung_dung_khac_bi_chan_theo_loai_du_lieu(self):
        out = self.stack.call("vy@appota.com", ask(ALLOWED_Q), client="khac")
        self.assertEqual((out["status"], out["reason"]), ("denied", "data_class_exceeds_client"))

    def test_gioi_han_luot_goi(self):
        for _ in range(3):
            self.assertEqual(self.linked_call("vy@appota.com", ask(ALLOWED_Q))["status"], "ok")
        out = self.stack.call("vy@appota.com", ask(ALLOWED_Q))
        self.assertEqual(out["status"], "rate_limited")
        self.assertGreater(out["retry_after_seconds"], 0)

    def test_nguon_la_va_nguoi_ngoai_cong_ty(self):
        self.assertEqual(self.stack.call("vy@appota.com", {"source": "hr.khong-co"})["reason"], "unknown_source")
        code, _ = post(self.stack.url, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                       {"X-Mock-Lark-User": "vy@gmail.com"})
        self.assertEqual(code, 401)

    def test_nguoi_hoi_khong_co_trong_danh_ba(self):
        out = self.linked_call("nguoi-la@appota.com", ask(ALLOWED_Q))
        self.assertEqual((out["status"], out["ly_do"]), ("error", "nguoi-hoi-khong-co-trong-danh-ba"))

    def test_nguon_tat(self):
        self.linked_call("vy@appota.com", ask(ALLOWED_Q))
        gateway.Http.gateway.cfg["sources"]["kb.oml-tra-cuu"]["url"] = "http://127.0.0.1:9/query"  # cổng không có ai nghe
        self.assertEqual(self.stack.call("vy@appota.com", ask(ALLOWED_Q))["reason"], "source_unavailable")

    def test_initialize_cho_biet_nguoi_dang_hoi(self):
        code, out = post(self.stack.url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                         {"X-Mock-Lark-User": "Vy@Appota.com"})
        self.assertIn("vy@appota.com", out["result"]["instructions"])


class SourceTest(unittest.TestCase):
    """Cửa nguồn gọi trực tiếp, không qua Gateway."""

    def setUp(self):
        source.Http.db_path = ":memory:"
        self.srv = serve(source.Http)
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/query"

    def test_khoa_giua_gateway_va_nguon(self):
        with mock.patch.dict(os.environ, {"OML_SOURCE_KEY": "khoa-thu-nghiem"}):
            self.assertEqual(post(self.url, ask(ALLOWED_Q), {"X-Gateway-User": "vy@appota.com"})[0], 401)
            code, out = post(self.url, ask(ALLOWED_Q), {"X-Gateway-User": "vy@appota.com",
                                                        "Authorization": "Bearer khoa-thu-nghiem"})
            self.assertEqual((code, out["status"]), (200, "ok"))

    def test_loi_dau_vao(self):
        h = {"X-Gateway-User": "vy@appota.com"}
        self.assertEqual(post(self.url, {"source": "kb.oml-tra-cuu", "filters": {}}, h)[1]["ly_do"], "thieu-cau-hoi")
        bad_date = {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": ALLOWED_Q, "ngay": "13/11"}}
        self.assertEqual(post(self.url, bad_date, h)[1]["ly_do"], "ngay-sai-dinh-dang")
        self.assertEqual(post(self.url, {"source": "hr.khac", "filters": {}}, h)[0], 404)
        self.assertEqual(post(self.url, ask(ALLOWED_Q))[0], 403)  # thiếu header danh tính

    def test_tu_choi_khong_lo_tai_lieu_han_che(self):
        code, out = post(self.url, ask("Tiến độ dự án X đến đâu rồi?"), {"X-Gateway-User": "lan@appota.com"})
        self.assertEqual(out["rows"], [])
        self.assertNotIn("CANARY", json.dumps(out, ensure_ascii=False))

    def test_chon_ban_theo_ngay(self):
        h = {"X-Gateway-User": "lan@appota.com"}
        old = post(self.url, {"source": "kb.oml-tra-cuu",
                              "filters": {"cau_hoi": "Nghỉ phép phải báo trước bao lâu?", "ngay": "2026-03-01"}}, h)[1]
        new = post(self.url, ask("Nghỉ phép phải báo trước bao lâu?"), h)[1]
        self.assertNotEqual(old["rows"][0]["trich_doan"], new["rows"][0]["trich_doan"])
        self.assertIn("5 ngày", new["rows"][0]["trich_doan"])


if __name__ == "__main__":
    unittest.main()
