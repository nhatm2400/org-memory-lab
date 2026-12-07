"""Cửa nguồn của Second Brain: nhận yêu cầu do AgentLize Gateway chuyển xuống, trả JSON theo hợp đồng nguồn.

Chạy trong thư mục org-memory-lab:
    python -m oml.source --port 8801        # HTTP JSON tại http://127.0.0.1:8801/query

Yêu cầu (POST /query):  {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": "...", "ngay": "YYYY-MM-DD"}}
Danh tính người hỏi:   header X-Gateway-User (email), do Gateway gắn, không lấy từ nội dung yêu cầu.
Khóa giữa Gateway và nguồn: nếu đặt biến môi trường OML_SOURCE_KEY thì mọi yêu cầu phải kèm "Authorization: Bearer <khóa>".

Ba chỗ sẽ đổi khi có Gateway thật đều nằm trong tệp này: IDENTITY_HEADER, user_of(), và lớp Http.
Lõi (Engine, KnowledgeBase) không biết gì về Gateway, nên đổi giao thức (ví dụ sang MCP) chỉ cần gọi lại query().
"""
import argparse
import hmac
import json
import os
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .engine import PROPOSED, Engine
from .kb import DATA, KnowledgeBase

SOURCE = "kb.oml-tra-cuu"
IDENTITY_HEADER = os.environ.get("OML_IDENTITY_HEADER", "X-Gateway-User")
ROW_FLAGS = ("chua-duyet", "da-sua", "mau-thuan")


def user_of(email: str, kb: KnowledgeBase) -> str | None:
    """Ổ cắm danh tính: đổi email Gateway gửi xuống thành mã người dùng trong danh bạ."""
    # shortcut: danh bạ giả lập chưa có email nên ghép theo phần trước @ (lan@appota.com là lan); nối danh bạ thật thì tra theo email
    uid = email.strip().lower().split("@")[0] if "@" in email else ""
    return uid if uid in kb.users else None


def _rows(ans, kb) -> list[dict]:
    rows = []
    for c in ans.citations:
        doc = kb.docs[c["doc_id"]]
        flags = {"chua-duyet": doc.status == "pending", "da-sua": doc.changed, "mau-thuan": "mau-thuan" in ans.flags}
        rows.append({"trich_doan": c["text"], "nguon": c["title"], "muc": c["section"], "loai": c["kind"],
                     "hieu_luc": c["effective"], "phu_trach": c["owner"], "phu_trach_truoc": c["previous_owners"],
                     "duyet_boi": c["validated_by"], "co": [f for f in ROW_FLAGS if flags[f]]})
    return rows


def error(reason: str) -> dict:
    return {"status": "error", "source": SOURCE, "ly_do": reason}


def query(request: dict, email: str, db_path=None, data_dir=None) -> tuple[int, dict]:
    """Xử lý một yêu cầu đã qua Gateway. Trả (mã HTTP, nội dung JSON)."""
    if request.get("source") != SOURCE:
        return 404, error("khong-co-nguon-nay")
    filters = request.get("filters") or {}
    question = str(filters.get("cau_hoi", "")).strip()
    if not question:
        return 400, error("thieu-cau-hoi")
    try:
        as_of = date.fromisoformat(filters["ngay"]) if filters.get("ngay") else None
    except (TypeError, ValueError):
        return 400, error("ngay-sai-dinh-dang")
    # shortcut: dựng lại kho ở mỗi lượt gọi để luôn thấy quyền và phiên bản mới nhất; kho lớn thì giữ kho trong bộ nhớ và theo dõi nhật ký
    kb = KnowledgeBase(db_path or DATA / "state.db", data_dir=data_dir or DATA)
    user = user_of(email or "", kb)
    if user is None:
        return 403, error("nguoi-hoi-khong-co-trong-danh-ba")
    ans = Engine(kb, PROPOSED).ask(user, question, as_of=as_of)
    body = {"status": "ok", "source": SOURCE, "as_of": ans.as_of, "rows": [] if ans.refused else _rows(ans, kb),
            "ghi_chu": ans.notes}
    if ans.refused:
        # cùng một lý do cho "không có tài liệu" và "không được xem", để không lộ tài liệu hạn chế có tồn tại
        body["ly_do"] = "khong-co-trong-pham-vi"
    return 200, body


def explain(question: str, email: str, db_path=None, data_dir=None, k: int = 3) -> dict:
    """Cho người quản trị xem vì sao một lượt hỏi được trả lời hay bị chặn. Không bao giờ trả cho người hỏi."""
    kb = KnowledgeBase(db_path or DATA / "state.db", data_dir=data_dir or DATA)
    user = user_of(email or "", kb)
    if user is None:
        return {"nguoi_hoi": None}
    e = Engine(kb, PROPOSED)
    e._refresh()
    idx = e._valid_versions([i for i, c in enumerate(e.chunks) if e._usable(c)], kb.today)
    docs = {e.chunks[i].doc_id for i in idx}
    seen = {d for d in docs if kb.can_read(user, kb.docs[d])}
    # tài liệu khớp câu hỏi nhất trong cả kho, kể cả tài liệu người hỏi không được xem; bỏ các đoạn khớp lẻ tẻ
    hits = e.index.search(question, 5, idx)
    top = []
    for i, _ in [(i, sc) for i, sc in hits if sc >= max(8, 0.6 * hits[0][1])][:k] if hits else []:
        d = kb.docs[e.chunks[i].doc_id]
        if d.meta["id"] not in [t["id"] for t in top]:
            top.append({"id": d.meta["id"], "ten": d.meta["title"], "quyen": d.meta["access"],
                        "duoc_xem": d.meta["id"] in seen})
    u = kb.users[user]
    return {"nguoi_hoi": kb.name(user), "chuc_danh": u.get("title", ""), "con_hoat_dong": u["active"],
            "duoc_xem": len(seen), "tong": len(docs), "khop_nhat": top}


class Http(BaseHTTPRequestHandler):
    db_path = None
    data_dir = None

    def _send(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(405, error("chi-nhan-post"))

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") != "/query":
            return self._send(404, error("dung-duong-dan-query"))
        key = os.environ.get("OML_SOURCE_KEY", "")
        got = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if key and not hmac.compare_digest(got.encode(), key.encode()):
            return self._send(401, error("sai-khoa-gateway"))
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 100_000:
                return self._send(413, error("yeu-cau-qua-lon"))
            req = json.loads(self.rfile.read(n))
            if not isinstance(req, dict):
                raise ValueError
        except ValueError:
            return self._send(400, error("json-khong-hop-le"))
        self._send(*query(req, self.headers.get(IDENTITY_HEADER, ""), self.db_path, self.data_dir))

    def log_message(self, *a):
        pass


def main(argv=None):
    p = argparse.ArgumentParser(description="Cửa nguồn Second Brain cho AgentLize Gateway")
    p.add_argument("--port", type=int, default=8801)
    p.add_argument("--host", default="127.0.0.1")
    a = p.parse_args(argv)
    if not os.environ.get("OML_SOURCE_KEY"):
        if a.host not in ("127.0.0.1", "localhost"):
            sys.exit("Mở ra ngoài máy thì phải đặt OML_SOURCE_KEY, nếu không ai cũng giả được header danh tính.")
        print("Chưa đặt OML_SOURCE_KEY: chỉ dùng trên máy này để thử.", file=sys.stderr)
    print(f"Nguồn {SOURCE} tại http://{a.host}:{a.port}/query (Ctrl+C để dừng)", file=sys.stderr)
    ThreadingHTTPServer((a.host, a.port), Http).serve_forever()


if __name__ == "__main__":
    main()
