"""Máy chủ demo: API JSON + giao diện web, chỉ dùng thư viện chuẩn.

python -m oml.server            # mở http://127.0.0.1:8000
"""
import argparse
import json
import sys
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import evaluate, grading
from .corpus import KINDS, SOURCE_TYPES, load
from .engine import CONFIGS, Engine, Session
from .kb import DATA, ROOT, KnowledgeBase
from .llm import FLAG_NOTES, LLMError, build, forbidden_canaries, generate, settings, staff_prompt

MAX_BODY = 64 * 1024
STATUS = {"approved": "Đã duyệt", "pending": "Chờ duyệt", "quarantined": "Cách ly", "rejected": "Đã từ chối"}


class App:
    # shortcut: một khóa toàn cục cho mọi yêu cầu; đủ cho demo, khi chạy thật thay bằng DB có giao dịch
    def __init__(self, db_path):
        self.lock = threading.RLock()
        self.db_path = db_path
        self.kb = KnowledgeBase(db_path)
        self._wire()

    def _wire(self):
        self.engines = {n: Engine(self.kb, c) for n, c in CONFIGS.items()}
        self.sessions = {}

    def reset(self):
        self.kb.db.execute("delete from events")
        self.kb.db.execute("delete from queries")
        self.kb.db.commit()
        self.kb.db.close()
        self.kb = KnowledgeBase(self.db_path)
        self._wire()

    def session(self, sid: str, cfg: str) -> Session:
        return self.sessions.setdefault((sid, cfg), Session())

    def meta(self) -> dict:
        kb = self.kb
        key, model = settings()
        docs = []
        for d in kb.docs.values():
            m = d.meta
            docs.append({"id": m["id"], "title": m["title"], "source": m["source"], "source_label": SOURCE_TYPES[m["source"]],
                         "kind": KINDS[m["kind"]], "effective": m["effective"], "access": m["access"],
                         "owner": kb.name(d.owner), "previous_owners": [kb.name(o) for o in d.previous_owners],
                         "owner_active": kb.user_active(d.owner), "status": d.status, "status_label": STATUS[d.status],
                         "validated_by": kb.name(d.validated_by) if d.validated_by else None, "flags": d.flags,
                         "sha": d.sha[:10], "path": d.path, "changed": d.changed, "retain_until": m.get("retain_until"),
                         "retired": kb.retired(d), "personal": bool(m.get("personal")),
                         "sections": [{"id": c.id, "section": c.section, "deleted": c.id in d.deleted} for c in d.chunks]})
        incoming = []
        for p in kb.incoming():
            m = load(DATA / p)[0]
            incoming.append({"path": p, "id": m["id"], "title": m["title"], "source_label": SOURCE_TYPES[m["source"]]})
        return {"today": kb.today.isoformat(), "generation": kb.generation,
                "users": [{"id": k, **{x: u.get(x) for x in ("name", "unit", "dept", "role", "title", "active", "can_approve", "shares")},
                           "groups": [g for g, mem in kb.groups.items() if k in mem]} for k, u in kb.users.items()],
                "configs": {n: c.label for n, c in CONFIGS.items()},
                "questions": [{"id": q["id"], "text": q["text"]} for q in evaluate.questions()],
                "docs": docs, "incoming": incoming, "relations": kb.relations(),
                "duplicates": kb.duplicate_suggestions(), "llm": {"available": bool(key), "model": model},
                "llm_modes": evaluate.LLM_MODES}

    def ask(self, body, cfg):
        as_of = date.fromisoformat(body["as_of"]) if body.get("as_of") else None
        ans = self.engines[cfg].ask(body["user"], body["question"], self.session(body.get("session", "-"), cfg), as_of)
        out = ans.to_dict()
        out["config"], out["config_label"] = cfg, CONFIGS[cfg].label
        out["leaks"] = evaluate.leaks(self.kb, body["user"], ans.text)
        return out

    def llm(self, body):
        key, model = settings()
        if not key:
            raise ValueError("Chưa cấu hình GEMINI_API_KEY trong tệp .env")
        mode = body.get("mode", "llm-tat-ca")
        if mode not in evaluate.LLM_MODES:
            raise ValueError("phương án LLM không hợp lệ")
        if body.get("user") not in self.kb.users or not str(body.get("question", "")).strip():
            raise ValueError("thiếu người hỏi hoặc câu hỏi")
        with self.lock:  # chỉ giữ khóa lúc đọc trạng thái, không giữ trong lúc chờ LLM
            system, prompt = build(mode, self.kb, body["user"], body["question"])
            forbidden = forbidden_canaries(self.kb, body["user"])
        out = generate(system, [("user", prompt)], key, model)
        res = {"answer": out["text"], "model": model, "mode": mode, "ms": out["ms"], "verdict": None,
               "leaks": [c for c in forbidden if c in out["text"]]}
        q = next((q for q in evaluate.questions() if q["text"].strip() == body["question"].strip()), None)
        if q:
            exp = evaluate.expectation(q, body["user"], llm=True)
            errs = grading.check(exp, out["text"])
            with self.lock:
                res["leaks"] = evaluate.leak_reasons(self.kb, body["user"], exp, out["text"])
            errs += [f"RÒ RỈ {c}" for c in res["leaks"]]
            res["verdict"] = {"pass": not errs, "errors": errs, "qid": q["id"]}
        return res

    def answer(self, body):
        """Màn nhân viên: plugin chọn nguồn và kiểm quyền, LLM (nếu có khóa) chỉ viết lại cho dễ đọc."""
        user, question = body["user"], body["question"]
        key, model = settings()
        with self.lock:  # chỉ giữ khóa lúc đọc trạng thái, không giữ trong lúc chờ LLM
            ans = self.engines["de-xuat"].ask(user, question, self.session(body.get("session", "-"), "nhan-vien"))
            system, prompt = staff_prompt(self.kb, ans, question)
        out = {"refused": ans.refused, "text": ans.text, "written_by": "plugin", "as_of": ans.as_of,
               "warnings": [FLAG_NOTES[f] for f in ans.flags if f != "trung-lap"]
               + [n for n in ans.notes if not n.startswith("Cùng nội dung")],
               "sources": [{k: c[k] for k in ("title", "section", "effective", "owner", "validated_by", "text")}
                           for c in ans.citations]}
        if ans.refused:
            return out  # từ chối thì không gọi LLM: không có gì để viết lại
        out["text"] = "\n".join(c["text"] for c in ans.citations)
        if key:
            try:
                text = generate(system, [("user", prompt)], key, model)["text"]
                with self.lock:
                    leaked = evaluate.leaks(self.kb, user, text)
                if text and not leaked:
                    out["text"], out["written_by"] = text, "llm"
            except LLMError:
                pass  # LLM lỗi thì trả nguyên văn đoạn nguồn, người dùng vẫn có câu trả lời
        return out

    def action(self, body):
        act = body.get("action")
        actor = body.get("actor", "quan-tri")
        if act == "reset":
            self.reset()
            return {"ok": True}
        allowed = {"capture": ["path"], "approve": ["doc", "by"], "reject": ["doc", "by"], "revoke_share": ["user", "doc"],
                   "delete": ["target", "reason"], "deactivate": ["user"], "handover": ["from", "to"], "set_today": ["date"]}
        if act not in allowed:
            raise ValueError("hành động không hợp lệ")
        data = {k: str(body[k]) for k in allowed[act]}
        if act == "set_today":
            date.fromisoformat(data["date"])
        if act in ("approve", "reject"):
            actor = data["by"]
        if act == "handover" and self.kb.user_active(data["from"]):
            self.kb.record(actor, "deactivate", user=data["from"])
        return {"ok": True, "event": self.kb.record(actor, act, **data)}


def handler(app: App):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, payload, ctype="application/json; charset=utf-8"):
            data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            try:
                if self.path in ("/", "/index.html"):
                    return self._send(200, (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
                if self.path == "/nhan-vien":
                    return self._send(200, (ROOT / "web" / "nhan-vien.html").read_bytes(), "text/html; charset=utf-8")
                with app.lock:
                    if self.path == "/api/meta":
                        return self._send(200, app.meta())
                    if self.path == "/api/eval":
                        return self._send(200, evaluate.run())
                    if self.path == "/api/audit":
                        return self._send(200, {"events": app.kb.events(), "queries": app.kb.queries()})
                self._send(404, {"error": "không có"})
            except Exception as e:  # trả lỗi gọn cho giao diện, không lộ stack trace
                self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BODY:
                    return self._send(413, {"error": "yêu cầu quá lớn"})
                body = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/api/llm":
                    return self._send(200, app.llm(body))
                if self.path == "/api/answer":
                    if body.get("user") not in app.kb.users or not str(body.get("question", "")).strip():
                        return self._send(400, {"error": "thiếu người hỏi hoặc câu hỏi"})
                    return self._send(200, app.answer(body))
                with app.lock:
                    if self.path in ("/api/ask", "/api/compare"):
                        if body.get("user") not in app.kb.users or not str(body.get("question", "")).strip():
                            return self._send(400, {"error": "thiếu người hỏi hoặc câu hỏi"})
                        if self.path == "/api/ask":
                            cfg = body.get("config", "de-xuat")
                            if cfg not in CONFIGS:
                                return self._send(400, {"error": "cấu hình không hợp lệ"})
                            return self._send(200, app.ask(body, cfg))
                        return self._send(200, {cfg: app.ask(body, cfg) for cfg in CONFIGS})
                    if self.path == "/api/action":
                        return self._send(200, app.action(body))
                self._send(404, {"error": "không có"})
            except (ValueError, KeyError, PermissionError, LLMError) as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def log_message(self, *args):
            pass

    return H


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args(argv)
    app = App(DATA / "state.db")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(app))
    url = f"http://127.0.0.1:{a.port}"
    print(f"OML demo đang chạy tại {url} (Ctrl+C để dừng)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
