"""Kho tri thức có trạng thái.

Trạng thái = các nguồn trên đĩa + phát lại nhật ký sự kiện (SQLite). Mọi thay đổi (nạp, duyệt, thu hồi,
xóa, bàn giao, đổi ngày hệ thống) đều là một sự kiện, nên nhật ký vừa là trạng thái vừa là audit trail.
"""
import json
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from . import corpus, guard
from .text import jaccard

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_TODAY = date(2026, 11, 13)  # ngày hệ thống của bản demo, đổi được bằng sự kiện set_today
NEEDS_REVIEW = {"chat", "hop", "ca-nhan"}  # trao đổi và ghi chú không tự thành tri thức chính thức

SCHEMA = """
create table if not exists events (id integer primary key, ts text, actor text, action text, data text);
create table if not exists queries (id integer primary key, ts text, user text, config text, question text,
  as_of text, cited text, refused integer, cache_hit integer, ms real);
"""


@dataclass
class Doc:
    meta: dict
    chunks: list
    path: str
    sha: str
    status: str                 # approved | pending | quarantined | rejected
    validated_by: str | None
    owner: str
    flags: dict = field(default_factory=dict)   # chen-lenh, du-lieu-ca-nhan
    deleted: set = field(default_factory=set)   # mã đoạn bị xóa theo yêu cầu
    previous_owners: list = field(default_factory=list)
    changed: bool = False


class KnowledgeBase:
    def __init__(self, db_path=":memory:", data_dir: Path = DATA):
        self.data_dir = Path(data_dir)
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.executescript(SCHEMA)
        self._reset_state()
        for path in sorted((self.data_dir / "docs").glob("*.md")):
            meta = corpus.load(path)[0]
            if meta["id"] in self.docs:
                raise ValueError(f"trùng id tài liệu {meta['id']}")
            self._add_doc(path)
        for _id, actor, action, data in self.db.execute("select id, actor, action, data from events order by id"):
            self._apply(action, json.loads(data))
        self._detect_changes()

    def __del__(self):
        try:
            self.db.close()
        except Exception:
            pass

    # ---------- trạng thái ----------
    def _reset_state(self):
        users = json.loads((self.data_dir / "users.json").read_text(encoding="utf-8"))
        self.users = {k: {**v, "active": True, "shares": list(v.get("shares", []))} for k, v in users["users"].items()}
        self.groups = {k: list(v) for k, v in users["groups"].items()}
        self.docs: dict[str, Doc] = {}
        self.today = DEFAULT_TODAY
        self.generation = 0      # tăng ở mọi thay đổi; cache đối chiếu với số này
        self.content_gen = 0     # tăng khi tập đoạn đổi (nạp, xóa)
        self.capture_gen = 0     # tăng khi có lần nạp; cấu hình đơn giản chụp lại quyền vào chỉ mục lúc này
        self.baseline = {}       # sha lần nạp gần nhất theo đường dẫn

    def _add_doc(self, path: Path):
        meta, chunks, sha = corpus.load(path)
        text = "\n".join(c.text for c in chunks)
        flags = {}
        if inj := guard.find_injection(text):
            flags["chen-lenh"] = inj
        if pii := guard.find_pii(text):
            flags["du-lieu-ca-nhan"] = pii
        status = meta.get("status") or ("pending" if meta["source"] in NEEDS_REVIEW else "approved")
        if "chen-lenh" in flags:
            status = "quarantined"
        rel = Path(path).resolve().relative_to(self.data_dir.resolve()).as_posix()
        self.docs[meta["id"]] = Doc(meta, chunks, rel, sha, status,
                                    meta.get("validated_by") if status == "approved" else None, meta["owner"], flags)
        self.content_gen += 1
        self.capture_gen += 1
        self.generation += 1

    def _apply(self, action: str, d: dict):
        if action == "baseline":
            self.baseline[d["path"]] = d["sha"]
        elif action == "capture":
            path = self.data_dir / d["path"]
            if path.exists():  # nguồn đã bị gỡ khỏi đĩa thì bỏ qua khi phát lại
                self._add_doc(path)
                self.baseline[d["path"]] = d["sha"]
        elif action in ("approve", "reject"):
            doc = self.docs.get(d["doc"])
            if doc:  # nguồn đã bị gỡ khỏi đĩa thì bỏ qua khi phát lại
                doc.status = "approved" if action == "approve" else "rejected"
                doc.validated_by = d["by"] if action == "approve" else None
                doc.changed = False
        elif action == "revoke_share":
            u = self.users[d["user"]]
            u["shares"] = [s for s in u["shares"] if s["doc"] != d["doc"]]
        elif action == "delete":
            doc_id = d["target"].split("#")[0]
            doc = self.docs.get(doc_id)
            if doc:
                doc.deleted |= {c.id for c in doc.chunks if c.id == d["target"] or d["target"] == doc_id}
                self.content_gen += 1
        elif action == "deactivate":
            self.users[d["user"]]["active"] = False
        elif action == "handover":
            for doc in self.docs.values():
                if doc.owner == d["from"]:
                    doc.previous_owners.append(doc.owner)
                    doc.owner = d["to"]
        elif action == "set_today":
            self.today = date.fromisoformat(d["date"])
        elif action == "source_changed":
            # ghi vào trạng thái (không chỉ trong bộ nhớ) để cảnh báo còn nguyên sau khi khởi động lại, tới khi được duyệt lại
            for doc in self.docs.values():
                if doc.path == d["path"]:
                    doc.changed = True
                    if doc.meta["source"] in NEEDS_REVIEW:
                        doc.status, doc.validated_by = "pending", None  # nội dung đổi thì phải duyệt lại
        else:
            raise ValueError(f"sự kiện không biết: {action}")
        self.generation += 1

    def record(self, actor: str, action: str, **data) -> dict:
        """Ghi một sự kiện vào nhật ký rồi áp dụng nó."""
        self._validate(actor, action, data)
        self._apply(action, data)
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        self.db.execute("insert into events (ts, actor, action, data) values (?,?,?,?)",
                        (ts, actor, action, json.dumps(data, ensure_ascii=False)))
        self.db.commit()
        return {"ts": ts, "actor": actor, "action": action, **data}

    def _validate(self, actor, action, d):
        if action in ("approve", "reject"):
            if d["doc"] not in self.docs:
                raise ValueError("không có tài liệu này")
            if not self.users.get(d["by"], {}).get("can_approve") or not self.users[d["by"]]["active"]:
                raise PermissionError(f"{d['by']} không có quyền duyệt tri thức")
        if action == "capture":
            path = (self.data_dir / d["path"]).resolve()
            if self.data_dir.resolve() not in path.parents or not path.is_file():
                raise ValueError("đường dẫn nguồn không hợp lệ")
            meta, _, sha = corpus.load(path)
            if meta["id"] in self.docs:
                raise ValueError(f"{meta['id']} đã được nạp")
            d["sha"] = sha
        if action == "delete" and d["target"].split("#")[0] not in self.docs:
            raise ValueError("không có tài liệu này")
        if action in ("revoke_share", "deactivate") and d["user"] not in self.users:
            raise ValueError("không có người dùng này")
        if action == "handover" and (d["from"] not in self.users or d["to"] not in self.users):
            raise ValueError("không có người dùng này")

    def _detect_changes(self):
        """So sha của các nguồn với lần nạp trước: lần chạy đầu ghi mốc, các lần sau phát hiện nguồn đã sửa."""
        for doc in self.docs.values():
            base = self.baseline.get(doc.path)
            if base is None:
                self.record("he-thong", "baseline", path=doc.path, sha=doc.sha)
            elif base != doc.sha:
                self.record("he-thong", "source_changed", path=doc.path, old=base, new=doc.sha)
                self.record("he-thong", "baseline", path=doc.path, sha=doc.sha)

    # ---------- truy vấn trạng thái ----------
    def chunks(self):
        for doc in self.docs.values():
            for c in doc.chunks:
                if c.id not in doc.deleted:
                    yield c

    def user_active(self, user: str) -> bool:
        return self.users.get(user, {}).get("active", False)

    def can_read(self, user: str, doc: Doc) -> bool:
        u = self.users.get(user)
        if not u or not u["active"]:
            return False
        if any(all(self._term(user, u, t) for t in alt.split("+")) for alt in doc.meta["access"].split("|")):
            return True
        return any(s["doc"] == doc.meta["id"] and date.fromisoformat(s["expires"]) >= self.today for s in u["shares"])

    def _term(self, user: str, u: dict, term: str) -> bool:
        kind, _, value = term.partition(":")
        if kind == "all":
            return True
        if kind == "dept":
            return u["dept"] == value
        if kind == "unit":
            return u.get("unit") == value
        if kind == "role":  # vai từ mức này trở lên; người không khai vai được coi là nhân viên
            return corpus.ROLES.index(u.get("role", "nhan-vien")) >= corpus.ROLES.index(value)
        return user in self.groups.get(value, [])  # group

    def retired(self, doc: Doc) -> bool:
        r = doc.meta.get("retain_until")
        return bool(r) and self.today > date.fromisoformat(r)

    def name(self, user: str) -> str:
        return self.users.get(user, {}).get("name", user)

    def incoming(self) -> list[str]:
        captured = {d.path for d in self.docs.values()}
        return [f"incoming/{p.name}" for p in sorted((self.data_dir / "incoming").glob("*.md"))
                if f"incoming/{p.name}" not in captured]

    def relations(self) -> list[dict]:
        rel = []
        for doc in self.docs.values():
            m = doc.meta
            for key, label in (("supersedes", "thay thế"), ("same_as", "trùng nội dung với"),
                               ("conflicts_with", "mâu thuẫn với")):
                if m.get(key):
                    rel.append({"from": m["id"], "rel": label, "to": m[key]})
        return rel

    def duplicate_suggestions(self, threshold: float = 0.4) -> list[dict]:
        """Cặp đoạn ở hai nguồn khác nhau giống nhau nhiều mà chưa được liên kết: gợi ý cho người duyệt."""
        linked = {(r["from"], r["to"].split("#")[0]) for r in self.relations()}
        linked |= {(b, a) for a, b in linked}
        chunks = list(self.chunks())
        out = []
        for i, a in enumerate(chunks):
            for b in chunks[i + 1:]:
                if a.doc_id == b.doc_id or (a.doc_id, b.doc_id) in linked:
                    continue
                s = jaccard(a.text, b.text)
                if s >= threshold:
                    out.append({"a": a.id, "b": b.id, "score": round(s, 2)})
        return out

    def events(self, limit=300):
        rows = self.db.execute("select id, ts, actor, action, data from events order by id desc limit ?", (limit,))
        return [{"id": i, "ts": ts, "actor": a, "action": act, "data": json.loads(d)} for i, ts, a, act, d in rows]

    def log_query(self, **row):
        self.db.execute("insert into queries (ts, user, config, question, as_of, cited, refused, cache_hit, ms) "
                        "values (?,?,?,?,?,?,?,?,?)",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), row["user"], row["config"], row["question"],
                         row["as_of"], json.dumps(row["cited"]), int(row["refused"]), int(row["cache_hit"]), row["ms"]))
        self.db.commit()

    def queries(self, limit=300):
        rows = self.db.execute("select ts, user, config, question, as_of, cited, refused, cache_hit, ms "
                               "from queries order by id desc limit ?", (limit,))
        keys = ("ts", "user", "config", "question", "as_of", "cited", "refused", "cache_hit", "ms")
        return [dict(zip(keys, r)) | {"cited": json.loads(r[5])} for r in rows]
