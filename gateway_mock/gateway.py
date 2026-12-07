"""AgentLize Gateway giả lập: một MCP server (Streamable HTTP) có đúng một tool source_query(source, filters).

Chạy trong thư mục org-memory-lab (cùng lúc với nguồn, ví dụ python -m oml.source):
    python -m gateway_mock.gateway --port 8800       # MCP tại http://127.0.0.1:8800/mcp

Bắt chước những gì đọc được từ skill agentlize-checkin, phần còn lại là suy ra (xem README, mục Gateway giả lập):
- Đăng nhập Lark giả: header X-Mock-Lark-User mang email người hỏi. Gateway thật lấy email từ đăng nhập Lark.
- Ứng dụng đang gọi: header X-Mock-Client (mặc định tho-than), dùng để chặn theo loại dữ liệu (denied, data_class_exceeds_client).
- Liên kết tài khoản theo nguồn: lần đầu trả needs_account_link kèm link_url; mở link là coi như đã đồng ý.
- Giới hạn lượt gọi mỗi phút theo người và nguồn (rate_limited).
- Chuyển yêu cầu xuống nguồn bằng HTTP JSON, gắn email người hỏi vào header X-Gateway-User và khóa nguồn vào Authorization.
Không import gì từ oml: đây là bản đứng thay cho một hệ thống khác, nguồn nào theo đúng hợp đồng cũng cắm vào được.
"""
import argparse
import hmac
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

CONFIG = Path(__file__).with_name("sources.json")
VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TOOL = {
    "name": "source_query",
    "description": "Đọc dữ liệu từ một nguồn đã đăng ký với AgentLize Gateway, bằng danh tính của người đang hỏi. "
                   "Nguồn tự lọc theo quyền của người hỏi.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Tên nguồn, ví dụ kb.oml-tra-cuu"},
            "filters": {"type": "object", "description": "Bộ lọc theo hợp đồng của từng nguồn"},
        },
        "required": ["source"],
    },
}


class Gateway:
    def __init__(self, config: dict, base_url: str):
        self.cfg, self.base_url = config, base_url.rstrip("/")
        # shortcut: liên kết tài khoản và đếm lượt gọi chỉ giữ trong bộ nhớ, khởi động lại là mất; đủ cho bản giả lập
        self.linked, self.pending, self.calls = set(), {}, defaultdict(deque)
        self.lock = threading.Lock()

    def login(self, email: str) -> str | None:
        email = (email or "").strip().lower()
        return email if email.rpartition("@")[2] in self.cfg["email_domains"] else None

    def intro(self, email: str) -> str:
        names = ", ".join(f"{k} ({v['description']})" for k, v in self.cfg["sources"].items())
        return f"Người dùng đang đăng nhập: {email}. Các nguồn đọc được qua source_query: {names}."

    def query(self, email: str, client: str, args: dict) -> dict:
        name = args.get("source")
        src = self.cfg["sources"].get(name)
        if src is None:
            return {"status": "error", "reason": "unknown_source", "available": list(self.cfg["sources"])}
        if src["data_class"] not in self.cfg["clients"].get(client, []):
            return {"status": "denied", "source": name, "reason": "data_class_exceeds_client",
                    "message": f"Ứng dụng '{client}' không được đọc dữ liệu loại '{src['data_class']}'. Hãy dùng qua Thổ Thần."}
        with self.lock:
            if src.get("account_link") and (email, name) not in self.linked:
                token = secrets.token_urlsafe(16)
                self.pending[token] = (email, name)
                return {"status": "needs_account_link", "source": name, "link_url": f"{self.base_url}/link?token={token}"}
            q, now = self.calls[(email, name)], time.monotonic()
            while q and now - q[0] >= 60:
                q.popleft()
            if len(q) >= src.get("per_minute", 10):
                return {"status": "rate_limited", "source": name, "retry_after_seconds": int(60 - (now - q[0])) + 1}
            q.append(now)
        return self.forward(name, src, email, args.get("filters") or {})

    def forward(self, name: str, src: dict, email: str, filters: dict) -> dict:
        headers = {"Content-Type": "application/json", "X-Gateway-User": email}
        if os.environ.get(src.get("key_env", "")):
            headers["Authorization"] = f"Bearer {os.environ[src['key_env']]}"
        req = urllib.request.Request(src["url"], json.dumps({"source": name, "filters": filters}).encode(), headers)
        try:
            with urllib.request.urlopen(req, timeout=src.get("timeout", 15)) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read())  # nguồn trả lỗi theo hợp đồng (thiếu câu hỏi, người hỏi lạ...)
            except ValueError:
                return {"status": "error", "source": name, "reason": "source_error", "http_status": e.code}
        except (urllib.error.URLError, OSError, ValueError):
            return {"status": "error", "source": name, "reason": "source_unavailable"}

    def link(self, token: str) -> bool:
        with self.lock:
            pair = self.pending.pop(token, None)
            if pair:
                self.linked.add(pair)
        return pair is not None

    def handle(self, msg: dict, email: str | None, client: str) -> dict | None:
        method, mid = msg.get("method"), msg.get("id")
        if mid is None:
            return None
        if method == "initialize":
            asked = msg.get("params", {}).get("protocolVersion")
            result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "agentlize-gateway-mock", "version": "0.1.0"}, "instructions": self.intro(email)}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [TOOL]}
        elif method == "tools/call":
            p = msg.get("params", {})
            if p.get("name") != TOOL["name"]:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"không có công cụ {p.get('name')}"}}
            out = self.query(email, client, p.get("arguments") or {})
            result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                      "structuredContent": out, "isError": out.get("status") == "error"}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"không hỗ trợ {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}


class Http(BaseHTTPRequestHandler):
    gateway: Gateway = None

    def _send(self, code, body=None, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else (json.dumps(body, ensure_ascii=False).encode() if body is not None else b"")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path != "/link":
            return self._send(405, {"error": "MCP chỉ nhận POST tại /mcp"})
        ok = self.gateway.link(parse_qs(url.query).get("token", [""])[0])
        text = "Đã liên kết tài khoản. Quay lại Thổ Thần và hỏi lại." if ok else "Link không hợp lệ hoặc đã dùng."
        self._send(200 if ok else 400, f"<meta charset='utf-8'><p>{text}</p>".encode(), "text/html; charset=utf-8")

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") != "/mcp":
            return self._send(404, {"error": "dùng đường dẫn /mcp"})
        key = os.environ.get("GATEWAY_MOCK_KEY", "")
        got = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if key and not hmac.compare_digest(got.encode(), key.encode()):
            return self._send(401, {"error": "sai khóa"})
        email = self.gateway.login(self.headers.get("X-Mock-Lark-User", ""))
        if email is None:
            return self._send(401, {"error": "chưa đăng nhập Lark (header X-Mock-Lark-User phải là email công ty)"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 1_000_000:
                return self._send(413, {"error": "yêu cầu quá lớn"})
            msg = json.loads(self.rfile.read(n))
            if not isinstance(msg, dict):
                raise ValueError
        except ValueError:
            return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON không hợp lệ"}})
        out = self.gateway.handle(msg, email, self.headers.get("X-Mock-Client", "tho-than"))
        self._send(202) if out is None else self._send(200, out)

    def log_message(self, *a):
        pass


def main(argv=None):
    p = argparse.ArgumentParser(description="AgentLize Gateway giả lập")
    p.add_argument("--port", type=int, default=8800)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--config", default=str(CONFIG))
    p.add_argument("--public-url", help="địa chỉ người dùng mở được, dùng cho link_url khi đặt sau đường hầm HTTPS")
    a = p.parse_args(argv)
    # có --public-url nghĩa là đang đặt sau đường hầm: máy chỉ nghe 127.0.0.1 nhưng ai có địa chỉ cũng gọi được
    if (a.public_url or a.host not in ("127.0.0.1", "localhost")) and not os.environ.get("GATEWAY_MOCK_KEY"):
        sys.exit("Mở ra ngoài máy thì phải đặt GATEWAY_MOCK_KEY, vì đăng nhập giả chỉ là một header.")
    Http.gateway = Gateway(json.loads(Path(a.config).read_text(encoding="utf-8")),
                           a.public_url or f"http://{a.host}:{a.port}")
    print(f"Gateway giả lập tại http://{a.host}:{a.port}/mcp (Ctrl+C để dừng)", file=sys.stderr)
    ThreadingHTTPServer((a.host, a.port), Http).serve_forever()


if __name__ == "__main__":
    main()
