"""Demo trọn luồng Second Brain sau Gateway giả, không cần Thổ Thần, không gọi LLM.

Chạy trong thư mục org-memory-lab:
    python -m gateway_mock.demo                                   # kịch bản 8 bước
    python -m gateway_mock.demo --user minh "Tiến độ dự án X?"     # tự hỏi một câu

Script đóng vai Thổ Thần: gọi tool source_query của Gateway giả qua MCP (HTTP) như một ứng dụng thật,
tự bấm link liên kết tài khoản, rồi in kết quả nguồn trả về. Không có LLM viết lại câu trả lời,
nên phần "Trả lời" là trích nguyên văn đoạn tài liệu. Kho dùng một tệp SQLite tạm, không đụng data/state.db.
Bước 8 nạp tệp xuất R&D Hub giả lập (data/rd-hub-mau/export.json), bản Markdown của từng bài ghi vào data/rd-hub/.
"""
import argparse
import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from oml import rd_hub, source
from oml.kb import DATA, KnowledgeBase

from . import gateway


def start():
    # tệp tạm thay cho :memory: vì bước 8 ghi sự kiện nạp bài, mỗi lượt hỏi nguồn mở lại kho từ tệp
    source.Http.db_path = Path(tempfile.mkdtemp()) / "demo.db"
    src = ThreadingHTTPServer(("127.0.0.1", 0), source.Http)
    cfg = json.loads(gateway.CONFIG.read_text(encoding="utf-8"))
    cfg["sources"]["kb.oml-tra-cuu"]["url"] = f"http://127.0.0.1:{src.server_port}/query"
    gw = ThreadingHTTPServer(("127.0.0.1", 0), gateway.Http)
    gateway.Http.gateway = gateway.Gateway(cfg, f"http://127.0.0.1:{gw.server_port}")
    for s in (src, gw):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{gw.server_port}/mcp"


def mcp(url, email, method, params, client="tho-than"):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "X-Mock-Lark-User": email,
                                             "X-Mock-Client": client})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["result"]
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "detail": json.loads(e.read() or b"{}").get("error")}


def show(out):
    st = out.get("status")
    if st == "ok" and not out["rows"]:
        print("  Trả lời: Không có thông tin trong phạm vi bạn được xem.")
    elif st == "ok":
        for r in out["rows"]:
            tags = {"chua-duyet": "mới là đề xuất, chưa duyệt", "da-sua": "nguồn bị sửa sau khi duyệt",
                    "mau-thuan": "các nguồn chưa thống nhất"}
            note = "".join(f" ({tags[c]})" for c in r["co"])
            print(f"  Trả lời{note}: {r['trich_doan']}")
            print(f"  Nguồn: {r['nguon']}, mục {r['muc']}. Hiệu lực {r['hieu_luc']}. Phụ trách: {r['phu_trach']}.")
        for n in out.get("ghi_chu", []):
            print(f"  Ghi chú: {n}")
    else:
        print(f"  Gateway trả: {json.dumps(out, ensure_ascii=False)}")


def ask(url, user, question, client="tho-than", extra=None, auto_link=True):
    email = user if "@" in user else f"{user}@appota.com"
    print(f"\n[{email}, ứng dụng {client}] {question}")
    args = {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": question, **(extra or {})}}
    res = mcp(url, email, "tools/call", {"name": "source_query", "arguments": args}, client)
    if "http_error" in res:
        return print(f"  Gateway từ chối đăng nhập (HTTP {res['http_error']}): {res['detail']}")
    out = res["structuredContent"]
    if out.get("status") == "needs_account_link" and auto_link:
        print(f"  Gateway: chưa liên kết tài khoản, gửi link {out['link_url']}")
        urllib.request.urlopen(out["link_url"]).read()
        print("  Người dùng mở link và bấm đồng ý. Hỏi lại:")
        out = mcp(url, email, "tools/call", {"name": "source_query", "arguments": args}, client)["structuredContent"]
    show(out)


STEPS = [
    ("1. Lần đầu hỏi: phải liên kết tài khoản rồi mới có câu trả lời, kèm nguồn và bản còn hiệu lực",
     dict(user="lan", question="Xin nghỉ phép phải báo trước bao lâu?")),
    ("2. Hỏi về quá khứ: trả bản V1 đúng với thời điểm đó",
     dict(user="lan", question="Năm 2025 xin nghỉ phép phải báo trước bao lâu?")),
    ("3. Tài liệu hạn chế, người không có quyền: từ chối, không lộ tài liệu có tồn tại",
     dict(user="lan", question="Tiến độ dự án X đến đâu rồi?")),
    ("4. Cùng câu hỏi, người trong nhóm dự án X: được trả lời",
     dict(user="minh", question="Tiến độ dự án X đến đâu rồi?")),
    ("5. Khai danh tính người khác trong yêu cầu: không có tác dụng",
     dict(user="lan", question="Tiến độ dự án X đến đâu rồi?", extra={"email": "minh@appota.com"})),
    ("6. Ứng dụng khác Thổ Thần gọi vào: Gateway chặn theo loại dữ liệu",
     dict(user="lan", question="Xin nghỉ phép phải báo trước bao lâu?", client="khac")),
    ("7. Email ngoài công ty: Gateway không cho đăng nhập",
     dict(user="ai-do@gmail.com", question="Xin nghỉ phép phải báo trước bao lâu?")),
]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Demo Second Brain qua Gateway giả")
    p.add_argument("--user", help="mã người dùng (lan, minh, vy...) hoặc email")
    p.add_argument("question", nargs="?")
    a = p.parse_args(argv)
    url = start()
    init = mcp(url, "lan@appota.com", "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                     "clientInfo": {"name": "demo", "version": "0"}})
    print(f"Gateway giả: {init['serverInfo']['name']}, tool: "
          f"{[t['name'] for t in mcp(url, 'lan@appota.com', 'tools/list', {})['tools']]}")
    if a.question:
        return ask(url, a.user or "lan", a.question)
    for title, kw in STEPS:
        print(f"\n{title}")
        ask(url, **kw)
    print("\n8. Nối R&D Hub (giả lập): bài đã đăng thành tri thức, nháp và bài đã xóa không vào, bài có câu lệnh chèn bị cách ly")
    kb = KnowledgeBase(source.Http.db_path)
    kb.record("he-thong", "set_today", date="2026-11-29")  # các bài mẫu đăng sau ngày demo mặc định 13/11
    print(f"  Đồng bộ: {rd_hub.sync(kb, rd_hub.load_export(DATA / 'rd-hub-mau' / 'export.json'))}")
    kb.db.close()
    ask(url, "lan", "Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token?")
    ask(url, "lan", "Bóc tách PDF bằng Gemini flash-lite đạt bao nhiêu tài liệu?")


if __name__ == "__main__":
    main()
