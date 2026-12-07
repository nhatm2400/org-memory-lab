"""MCP server (stdio) cho plugin OML: một công cụ hoi_tri_thuc. Chỉ dùng thư viện chuẩn.

Chạy trong thư mục org-memory-lab:
    python -m oml.mcp_server                # stdio, người hỏi lấy từ biến môi trường OML_USER
    python -m oml.mcp_server --http 8765    # Streamable HTTP tại http://127.0.0.1:8765/mcp, người hỏi lấy từ header X-OML-User
Người hỏi do bên cài đặt đặt (biến môi trường hoặc header), không lấy từ tham số của agent,
vì agent có thể bị câu hỏi dẫn dắt để khai sai danh tính.
"""
import hmac
import json
import os
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .engine import PROPOSED, Engine
from .kb import DATA, KnowledgeBase

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TOOL = {
    "name": "hoi_tri_thuc",
    "description": "Tra cứu quy trình, quyết định, tài liệu nội bộ của công ty. Trả về câu trả lời theo bản còn hiệu lực, "
                   "kèm nguồn trích dẫn, chỉ từ tài liệu người hỏi được xem. Gọi lại cho mỗi câu hỏi, không dùng lại kết quả cũ.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "cau_hoi": {"type": "string", "description": "Câu hỏi của người dùng, giữ nguyên lời"},
            "ngay": {"type": "string", "description": "Tùy chọn, dạng YYYY-MM-DD, khi người dùng hỏi về một thời điểm trong quá khứ"},
        },
        "required": ["cau_hoi"],
    },
}


def call(args: dict, db_path=None, user=None) -> dict:
    user = user or os.environ.get("OML_USER", "")
    try:
        question = str(args.get("cau_hoi", "")).strip()
        if not question:
            raise ValueError("thiếu cau_hoi")
        as_of = date.fromisoformat(args["ngay"]) if args.get("ngay") else None
        # shortcut: dựng lại kho ở mỗi lượt gọi để luôn thấy quyền và phiên bản mới nhất; kho lớn thì giữ kho trong bộ nhớ và theo dõi nhật ký
        kb = KnowledgeBase(db_path or DATA / "state.db")
        if user not in kb.users:
            raise ValueError("chưa khai người hỏi (OML_USER hoặc header X-OML-User), hoặc người này không có trong danh bạ")
        text = Engine(kb, PROPOSED).ask(user, question, as_of=as_of).text
        return {"content": [{"type": "text", "text": text}], "isError": False}
    except ValueError as e:
        return {"content": [{"type": "text", "text": f"Lỗi: {e}"}], "isError": True}


def handle(msg: dict, db_path=None, user=None) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # thông báo (notifications/initialized...) không cần trả lời
    if method == "initialize":
        asked = msg.get("params", {}).get("protocolVersion")
        result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "org-memory", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        p = msg.get("params", {})
        if p.get("name") != TOOL["name"]:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"không có công cụ {p.get('name')}"}}
        result = call(p.get("arguments") or {}, db_path, user)
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"không hỗ trợ {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


class Http(BaseHTTPRequestHandler):
    """Streamable HTTP tối giản: mỗi POST một thông điệp JSON-RPC, trả JSON. Không mở luồng SSE, không giữ phiên."""
    db_path = None

    def _send(self, code, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(405, {"error": "chỉ nhận POST"})

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") != "/mcp":
            return self._send(404, {"error": "dùng đường dẫn /mcp"})
        key = os.environ.get("OML_API_KEY", "")
        got = self.headers.get("Authorization", "").removeprefix("Bearer ").strip() or self.headers.get("X-API-Key", "")
        if key and not hmac.compare_digest(got.encode(), key.encode()):
            return self._send(401, {"error": "sai khóa"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 1_000_000:
                return self._send(413, {"error": "yêu cầu quá lớn"})
            msg = json.loads(self.rfile.read(n))
            if not isinstance(msg, dict):
                raise ValueError
        except ValueError:
            return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON không hợp lệ"}})
        out = handle(msg, self.db_path, self.headers.get("X-OML-User"))
        self._send(202) if out is None else self._send(200, out)

    def log_message(self, *a):
        pass


def serve_http(port: int, host="127.0.0.1"):
    # shortcut: chỉ nghe trên máy này; muốn Thổ Thần bản web gọi được thì cần đặt sau HTTPS công khai và đặt OML_API_KEY
    print(f"MCP server tại http://{host}:{port}/mcp (Ctrl+C để dừng)", file=sys.stderr)
    ThreadingHTTPServer((host, port), Http).serve_forever()


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--http":
        return serve_http(int(sys.argv[2]))
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            out = handle(json.loads(line))
        except json.JSONDecodeError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON không hợp lệ"}}
        if out is not None:
            print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
