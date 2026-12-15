"""Chạy cả bộ Second Brain trên máy để nối với Thổ Thần, kèm màn theo dõi trực tiếp. Một lệnh, không gọi LLM.

Chạy trong thư mục org-memory-lab:
    python -m gateway_mock.live                                    # thử trên máy
    python -m gateway_mock.live --public-url https://<đường-hầm>   # khi đã mở đường hầm tới cổng 8800

Ba phần, cùng một tiến trình:
- Cửa nguồn Second Brain  http://127.0.0.1:8801/query   (chỉ trong máy)
- Gateway giả (MCP)       http://127.0.0.1:8800/mcp     (đặt sau đường hầm để Thổ Thần gọi)
- Màn theo dõi            http://127.0.0.1:8802          (chỉ trong máy, mở bằng trình duyệt)

Màn theo dõi hiện từng lượt Thổ Thần gọi xuống: ai hỏi, Gateway cho qua hay chặn, Second Brain cho người đó xem
bao nhiêu tài liệu, tài liệu khớp nhất có bị chặn không, và trả gì về Thổ Thần. Trên màn này chọn được vai người hỏi
(thay cho đăng nhập Lark của Gateway thật) và bấm các tình huống thu hồi quyền, bàn giao.
Kho dùng tệp SQLite tạm, không đụng data/state.db; ngày hệ thống đặt 29/11/2026 và đã nạp bài R&D Hub giả lập.

Nối R&D Hub thật: thêm --rd-hub-export <tệp do worker/export_cards.py của agentlize-headquarters xuất>. Màn theo dõi có
nút "Nạp bài mới từ R&D Hub" đọc lại tệp đó mỗi lần bấm. Khi có tùy chọn này, ngày hệ thống là ngày thật hôm nay
(đổi bằng --today) để bài đăng tháng 12 có hiệu lực.
"""
import argparse
import json
import os
import re
import secrets
import sys
import tempfile
import threading
import time
import urllib.request
from collections import deque
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from oml import rd_hub, source
from oml.kb import DATA, KnowledgeBase

from . import gateway

WEB = Path(__file__).resolve().parents[1] / "web" / "theo-doi.html"
PEOPLE = ["lan", "minh", "an", "hung", "thao"]
RD_LIVE = DATA / "rd-hub-live"  # bản Markdown của bài R&D Hub thật; kho chỉ nạp tệp nằm trong data/, đã gitignore
ORIGIN = threading.local()


def readable_access(rule: str) -> str:
    words = {"all": "mọi nhân viên", "group": "nhóm", "dept": "phòng", "unit": "công ty", "role": "vai trò"}
    def term(t):
        kind, _, value = t.partition(":")
        return f"{words.get(kind, kind)} {value.replace('-', ' ')}".strip()
    return " hoặc ".join(" và ".join(term(t) for t in alt.split("+")) for alt in rule.split("|"))


class Store:
    """Kho tạm của buổi demo; làm lại thì tạo tệp mới."""

    def __init__(self, rd_export=None, today="2026-11-29", rd_dir=RD_LIVE):
        self.rd_export, self.today, self.rd_dir, self.rd_loaded = rd_export, today, rd_dir, False
        self.reset()

    def reset(self):
        self.db = Path(tempfile.mkdtemp()) / "live.db"
        kb = KnowledgeBase(self.db)
        kb.record("he-thong", "set_today", date=self.today)  # các bài R&D Hub mẫu đăng sau ngày demo mặc định 13/11
        rd_hub.sync(kb, rd_hub.load_export(DATA / "rd-hub-mau" / "export.json"))
        kb.db.close()
        source.Http.db_path = self.db
        if self.rd_loaded:  # làm lại không làm mất bài R&D Hub thật đã nạp
            self.load_rd_hub()

    def load_rd_hub(self) -> dict:
        """Đọc lại tệp xuất R&D Hub và nạp vào kho đang phục vụ; trả số bài nạp mới, cập nhật, gỡ và số thẻ trong tệp."""
        if not self.rd_export:
            raise ValueError("chưa khởi động với --rd-hub-export <tệp>")
        export = rd_hub.load_export(self.rd_export)
        kb = KnowledgeBase(self.db)
        try:
            count = rd_hub.sync(kb, export, self.rd_dir)
        finally:
            kb.db.close()
        self.rd_loaded = True
        return count | {"bai": len(export["posts"]), "the": sum(len(p.get("sources") or []) for p in export["posts"])}

    def record(self, actor, action, **data):
        kb = KnowledgeBase(self.db)
        try:
            kb.record(actor, action, **data)
        finally:
            kb.db.close()


class LiveGateway(gateway.Gateway):
    def __init__(self, cfg, base_url, store: Store):
        super().__init__(cfg, base_url)
        self.store, self.acting, self.feed, self.seq = store, "lan@appota.com", deque(maxlen=50), 0

    def intro(self, email):
        # người hỏi đổi theo vai chọn trên màn theo dõi, nên không ghi cố định một người vào lời giới thiệu
        return super().intro(email).replace(f"Người dùng đang đăng nhập: {email}. ", "Người hỏi do Gateway xác định ở từng lượt gọi. ")

    def login(self, email):
        # Gateway thật lấy người hỏi từ đăng nhập Lark; ở đây header nếu có, không thì vai đang chọn trên màn theo dõi
        return super().login(email or self.acting)

    def query(self, email, client, args):
        out = super().query(email, client, args)
        for r in out.get("rows", []):
            # mã CANARY chỉ để bộ kiểm định dò rò rỉ; bỏ đi để người xem demo không thấy chuỗi lạ
            r["trich_doan"] = re.sub(r"\s*CANARY-[A-Z0-9-]+", "", r["trich_doan"])
        filters = args.get("filters") or {}
        q = str(filters.get("cau_hoi", ""))
        entry = {"gio": time.strftime("%H:%M:%S"), "nguon_goi": getattr(ORIGIN, "name", "Thổ Thần"), "email": email,
                 "ung_dung": client, "nguon": args.get("source"), "cau_hoi": q, "ngay": filters.get("ngay"),
                 "cong": out.get("status"), "cong_ly_do": out.get("reason") or out.get("ly_do"), "rows": out.get("rows", [])}
        if out.get("status") in ("ok", "error") and q:
            x = source.explain(q, email, self.store.db)
            for t in x.get("khop_nhat", []):
                t["quyen"] = readable_access(t["quyen"])
            entry["sb"] = x
        with self.lock:
            self.seq += 1
            entry["so"] = self.seq
            self.feed.appendleft(entry)
        return out


class LiveHttp(gateway.Http):
    def do_POST(self):
        ORIGIN.name = "Thử trên màn theo dõi" if self.headers.get("X-Demo-Origin") == "man-theo-doi" else "Thổ Thần"
        super().do_POST()


def ask_gateway(gw_url: str, question: str) -> dict:
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "source_query", "arguments": {
        "source": "kb.oml-tra-cuu", "filters": {"cau_hoi": question}}}}
    req = urllib.request.Request(gw_url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "X-Demo-Origin": "man-theo-doi",
        "Authorization": f"Bearer {os.environ['GATEWAY_MOCK_KEY']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["result"]["structuredContent"]


def monitor_handler(gw: LiveGateway, gw_url: str, public: str):
    class Monitor(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                return self._send(200, WEB.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/state":
                kb = KnowledgeBase(gw.store.db)
                people = [{"email": f"{u}@appota.com", "ten": kb.name(u), "chuc_danh": kb.users[u].get("title", ""),
                           "con_hoat_dong": kb.users[u]["active"]} for u in PEOPLE]
                kb.db.close()
                return self._send(200, {"acting": gw.acting, "people": people, "feed": list(gw.feed),
                                        "mcp": f"{public}/mcp" if public else gw_url})
            self._send(404, {"error": "không có"})

        def do_POST(self):
            # shortcut: không có đăng nhập vì chỉ nghe 127.0.0.1 và dữ liệu là giả lập; đừng mở cổng này ra ngoài
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                return self._send(400, {"error": "JSON không hợp lệ"})
            if self.path == "/api/acting":
                email = str(req.get("email", ""))
                if email.split("@")[0] not in PEOPLE:
                    return self._send(400, {"error": "không có người này"})
                gw.acting = email
                return self._send(200, {"ok": True})
            if self.path == "/api/action":
                kind = req.get("loai")
                try:
                    if kind == "nap-rd-hub":
                        c = gw.store.load_rd_hub()
                        return self._send(200, {"ok": True, "thong_bao": (
                            f"R&D Hub có {c['bai']} bài và {c['the']} thẻ tri thức. Đã đưa vào Second Brain {c['nap_moi']} bài mới, "
                            f"cập nhật {c['cap_nhat']} bài, gỡ {c['go']} bài.")})
                    if kind == "thu-hoi":
                        gw.store.record("minh", "revoke_share", user="an", doc="du-an-x")
                    elif kind == "ban-giao":
                        gw.store.record("thao", "handover", **{"from": "hung", "to": "thao"})
                        gw.store.record("he-thong", "deactivate", user="hung")
                    elif kind == "lam-lai":
                        gw.store.reset()
                        gw.feed.clear()
                    else:
                        return self._send(400, {"error": "không có tình huống này"})
                except (ValueError, PermissionError) as e:
                    return self._send(409, {"error": str(e)})
                return self._send(200, {"ok": True})
            if self.path == "/api/hoi":
                q = str(req.get("cau_hoi", "")).strip()
                if not q:
                    return self._send(400, {"error": "thiếu câu hỏi"})
                return self._send(200, ask_gateway(gw_url, q))
            self._send(404, {"error": "không có"})

        def log_message(self, *a):
            pass
    return Monitor


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Second Brain chạy trên máy, nối Thổ Thần qua Gateway giả, kèm màn theo dõi")
    p.add_argument("--public-url", default="", help="địa chỉ đường hầm HTTPS trỏ tới cổng Gateway")
    p.add_argument("--port-gateway", type=int, default=8800)
    p.add_argument("--port-nguon", type=int, default=8801)
    p.add_argument("--port-theo-doi", type=int, default=8802)
    p.add_argument("--rd-hub-export", help="tệp JSON do worker/export_cards.py xuất từ R&D Hub")
    p.add_argument("--today", type=date.fromisoformat, help="ngày hệ thống của kho; mặc định 29/11/2026, "
                   "hoặc hôm nay nếu có --rd-hub-export")
    a = p.parse_args(argv)
    if not os.environ.get("GATEWAY_MOCK_KEY"):
        os.environ["GATEWAY_MOCK_KEY"] = secrets.token_urlsafe(24)
    today = a.today or (date.today() if a.rd_hub_export else date(2026, 11, 29))
    store = Store(a.rd_hub_export, today.isoformat())
    src = ThreadingHTTPServer(("127.0.0.1", a.port_nguon), source.Http)
    cfg = json.loads(gateway.CONFIG.read_text(encoding="utf-8"))
    # liên kết tài khoản tắt để buổi demo đổi vai liên tục không phải mở link mỗi lần; bản giả lập thường vẫn bật
    cfg["sources"]["kb.oml-tra-cuu"].update(url=f"http://127.0.0.1:{a.port_nguon}/query", account_link=False,
                                            per_minute=60)
    gw_url = f"http://127.0.0.1:{a.port_gateway}/mcp"
    gw = LiveGateway(cfg, a.public_url or f"http://127.0.0.1:{a.port_gateway}", store)
    LiveHttp.gateway = gw
    gws = ThreadingHTTPServer(("127.0.0.1", a.port_gateway), LiveHttp)
    mon = ThreadingHTTPServer(("127.0.0.1", a.port_theo_doi), monitor_handler(gw, gw_url, a.public_url.rstrip("/")))
    for s in (src, gws):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    mcp = f"{a.public_url.rstrip('/')}/mcp" if a.public_url else gw_url
    print(f"Màn theo dõi:  http://127.0.0.1:{a.port_theo_doi}  (mở bằng trình duyệt)\n"
          f"MCP cho Thổ Thần: {mcp}\n"
          f"Header cần thêm trên Thổ Thần:  Authorization: Bearer {os.environ['GATEWAY_MOCK_KEY']}\n"
          f"Khóa đổi mỗi lần chạy, trừ khi đặt sẵn biến môi trường GATEWAY_MOCK_KEY. Ctrl+C để dừng.")
    try:
        mon.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
