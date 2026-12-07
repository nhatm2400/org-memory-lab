"""Pipeline trả lời của plugin. Hai cấu hình để so sánh: RAG thường và cấu hình đề xuất của OML."""
import re
import time
from dataclasses import dataclass, field
from datetime import date

from .bm25 import BM25
from .corpus import KINDS, SOURCE_TYPES
from .kb import KnowledgeBase
from .temporal import parse_as_of, vague_past
from .text import norm

# Một câu cho mọi lý do từ chối (không có quyền, kho không có, nguồn bị cách ly, hỏi khác từ) để không lộ tài liệu có
# tồn tại hay không; phần gợi ý cũng cố định nên không tiết lộ thêm gì.
REFUSAL = ("Không có thông tin trong phạm vi bạn được xem. "
           "Bạn có thể thử diễn đạt lại câu hỏi, hoặc hỏi trực tiếp phòng phụ trách.")


@dataclass(frozen=True)
class Config:
    name: str
    label: str
    live_acl: bool       # kiểm quyền theo trạng thái hiện tại; False = quyền chụp vào chỉ mục lúc nạp
    pre_filter: bool     # lọc quyền trước khi xếp hạng; False = lấy top-k rồi mới lọc
    supersedes: bool     # quan hệ thay thế + mốc thời gian; False = bản có ngày mới nhất thắng
    temporal: bool       # tự đọc mốc thời gian trong câu hỏi
    review: bool         # tôn trọng trạng thái duyệt, cách ly, mâu thuẫn
    retention: bool      # loại tri thức quá hạn lưu giữ
    continuity: bool     # tri thức không phụ thuộc tài khoản người phụ trách
    dedupe: bool         # gộp nguồn trùng về bản gốc
    versioned_cache: bool  # cache tự mất hiệu lực khi kho thay đổi
    k: int = 4
    min_coverage: float = 0.5


SIMPLE = Config("don-gian", "RAG thường", False, False, False, False, False, False, False, False, False)
PROPOSED = Config("de-xuat", "Plugin OML", True, True, True, True, True, True, True, True, True)
CONFIGS = {c.name: c for c in (SIMPLE, PROPOSED)}


@dataclass
class Answer:
    text: str
    citations: list
    refused: bool
    flags: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    as_of: str = ""
    as_of_source: str = ""
    trace: list = field(default_factory=list)
    cache_hit: bool = False
    ms: float = 0.0
    generation: int = 0

    def to_dict(self):
        return {k: getattr(self, k) for k in ("text", "citations", "refused", "flags", "notes", "as_of",
                                               "as_of_source", "trace", "cache_hit", "ms")}


class Session:
    """Một cuộc chat. Cache câu trả lời sống theo phiên."""

    def __init__(self):
        self.cache: dict = {}


def vn_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def family(doc_id: str) -> str:
    return re.sub(r"-v\d+$", "", doc_id)


class Engine:
    def __init__(self, kb: KnowledgeBase, config: Config):
        self.kb, self.cfg = kb, config
        self._content_gen = self._capture_gen = None

    # ---------- chỉ mục ----------
    def _refresh(self):
        if self._content_gen != self.kb.content_gen:
            self.chunks = list(self.kb.chunks())
            self.index = BM25([f"{c.meta['title']} {c.section} {c.text}" for c in self.chunks])
            self._content_gen = self.kb.content_gen
        if not self.cfg.live_acl and self._capture_gen != self.kb.capture_gen:
            # RAG thường: danh sách người được đọc ghi vào chỉ mục lúc nạp, chỉ cập nhật ở lần nạp sau
            self.acl = {c.id: {u for u in self.kb.users if self.kb.can_read(u, self.kb.docs[c.doc_id])}
                        for c in self.kb.chunks()}
            self._capture_gen = self.kb.capture_gen

    def _readable(self, user: str, c) -> bool:
        if self.cfg.live_acl:
            return self.kb.can_read(user, self.kb.docs[c.doc_id])
        return user in self.acl.get(c.id, ())

    # ---------- chọn phiên bản ----------
    def _valid_versions(self, idx: list[int], as_of: date) -> list[int]:
        docs = self.kb.docs
        if not self.cfg.supersedes:
            newest = {}
            for i in idx:
                m = self.chunks[i].meta
                f = family(m["id"])
                newest[f] = max(newest.get(f, ""), m["effective"])
            return [i for i in idx if self.chunks[i].meta["effective"] == newest[family(self.chunks[i].meta["id"])]]
        day = as_of.isoformat()
        live = [i for i in idx if self.chunks[i].meta["effective"] <= day and not self._draft_replacement(self.chunks[i])]
        replaced = {docs[self.chunks[i].doc_id].meta.get("supersedes") for i in live} - {None}
        out = []
        for i in live:
            c = self.chunks[i]
            same = c.meta.get("same_as")
            if c.doc_id in replaced or c.id in replaced:
                continue
            if same and (same in replaced or same.split("#")[0] in replaced):
                continue  # bản sao của một mục đã bị thay thì cũng hết hiệu lực
            out.append(i)
        return out

    def _draft_replacement(self, c) -> bool:
        """Bản thay thế còn chờ duyệt thì chưa có hiệu lực: bản đang áp dụng phải giữ nguyên."""
        return self.cfg.review and bool(c.meta.get("supersedes")) and self.kb.docs[c.doc_id].status == "pending"

    # ---------- trả lời ----------
    def ask(self, user: str, question: str, session: Session | None = None, as_of: date | None = None) -> Answer:
        t0 = time.perf_counter()
        self._refresh()
        session = session or Session()
        kb = self.kb
        as_of_source = "chọn tay" if as_of else ""
        if as_of is None and self.cfg.temporal:
            as_of, matched = parse_as_of(question, kb.today)
            as_of_source = f"tự nhận từ câu hỏi: \"{matched}\"" if as_of else ""
        unread = vague_past(question) if as_of is None and self.cfg.temporal else None
        as_of = as_of or kb.today
        as_of_source = as_of_source or "ngày hệ thống"

        key = (user, norm(question).strip(), as_of.isoformat())
        hit = session.cache.get(key)
        if hit and (not self.cfg.versioned_cache or hit.generation == kb.generation):
            ans = Answer(**{**hit.__dict__, "cache_hit": True})
            ans.trace = hit.trace + [{"step": "Cache", "detail": "trả lại câu trả lời đã lưu trong phiên"}]
            ans.ms = round((time.perf_counter() - t0) * 1000, 2)
            self._log(user, question, ans)
            return ans

        trace = [{"step": "Mốc thời gian", "detail": f"{as_of.isoformat()} ({as_of_source})"}]
        if not kb.user_active(user) and self.cfg.live_acl:
            ans = Answer(REFUSAL, [], True, trace=trace + [{"step": "Danh tính", "detail": "tài khoản không còn hoạt động"}])
            return self._finish(ans, user, question, session, key, as_of, as_of_source, t0)

        idx = list(range(len(self.chunks)))
        idx = [i for i in idx if self._usable(self.chunks[i])]
        trace.append({"step": "Trạng thái và lưu giữ", "detail": f"{len(idx)} đoạn còn dùng được"})
        idx = self._valid_versions(idx, as_of)
        trace.append({"step": "Chọn phiên bản", "detail": f"{len(idx)} đoạn có hiệu lực tại {as_of.isoformat()}"
                      if self.cfg.supersedes else f"{len(idx)} đoạn (bản có ngày mới nhất thắng)"})
        if self.cfg.pre_filter:
            idx = [i for i in idx if self._readable(user, self.chunks[i])]
            trace.append({"step": "Kiểm quyền (trước xếp hạng)", "detail": f"{len(idx)} đoạn {kb.name(user)} được xem"})
        hits = self.index.search(question, self.cfg.k, idx)
        trace.append({"step": "Truy xuất BM25", "detail": ", ".join(f"{self.chunks[i].id} ({s:.1f})" for i, s in hits) or "không có"})
        if not self.cfg.pre_filter:
            hits = [(i, s) for i, s in hits if self._readable(user, self.chunks[i])]
            trace.append({"step": "Kiểm quyền (sau xếp hạng)", "detail": f"còn {len(hits)} đoạn"})
        ans = self._compose(question, hits, idx, user)
        if unread and not ans.refused:  # không đoán mốc thời gian: nói rõ đang trả lời theo bản hiện hành
            note = "Chưa đọc được mốc thời gian trong câu hỏi, câu trả lời theo quy định hiện hành."
            ans.text += "\n" + note
            ans.notes.append(note)
        ans.trace = trace + ans.trace
        return self._finish(ans, user, question, session, key, as_of, as_of_source, t0)

    def _usable(self, c) -> bool:
        doc = self.kb.docs[c.doc_id]
        if self.cfg.review and doc.status in ("quarantined", "rejected"):
            return False
        if self.cfg.retention and self.kb.retired(doc):
            return False
        if not self.cfg.continuity and doc.meta.get("personal") and not self.kb.user_active(doc.meta["owner"]):
            return False  # RAG thường đọc thẳng không gian cá nhân: tài khoản bị xóa thì tri thức mất theo
        return True

    def _finish(self, ans, user, question, session, key, as_of, as_of_source, t0):
        ans.as_of, ans.as_of_source = as_of.isoformat(), as_of_source
        ans.generation = self.kb.generation
        ans.ms = round((time.perf_counter() - t0) * 1000, 2)
        session.cache[key] = ans
        self._log(user, question, ans)
        return ans

    def _log(self, user, question, ans):
        self.kb.log_query(user=user, config=self.cfg.name, question=question, as_of=ans.as_of,
                          cited=[c["id"] for c in ans.citations], refused=ans.refused, cache_hit=ans.cache_hit, ms=ans.ms)

    def _cite(self, c) -> dict:
        doc = self.kb.docs[c.doc_id]
        owner = doc.owner if self.cfg.continuity else doc.meta["owner"]
        return {"id": c.id, "doc_id": c.doc_id, "title": c.meta["title"], "section": c.section, "text": c.text,
                "source": SOURCE_TYPES[c.meta["source"]], "kind": KINDS[c.meta["kind"]],
                "effective": c.meta["effective"], "owner": self.kb.name(owner),
                "previous_owners": [self.kb.name(o) for o in doc.previous_owners] if self.cfg.continuity else [],
                "validated_by": self.kb.name(doc.validated_by) if doc.validated_by else None, "status": doc.status}

    def _compose(self, question, hits, pool, user) -> Answer:
        # shortcut: câu trả lời trích nguyên văn đoạn tốt nhất; bước sinh bằng LLM nằm ở llm.py (phương án C)
        if not hits or self.index.coverage(question, hits[0][0]) < self.cfg.min_coverage:
            why = "không có đoạn nào" if not hits else f"độ phủ {self.index.coverage(question, hits[0][0]):.2f} dưới ngưỡng {self.cfg.min_coverage}"
            return Answer(REFUSAL, [], True, trace=[{"step": "Kết luận", "detail": f"từ chối: {why}"}])
        top = self.chunks[hits[0][0]]
        flags, notes = [], []
        pool_ids = {self.chunks[i].id: self.chunks[i] for i in pool}
        if self.cfg.dedupe:
            canon = top.meta.get("same_as")
            if canon and canon in pool_ids and self._readable(user, pool_ids[canon]):
                notes.append(f"Cùng nội dung cũng có ở {top.meta['title']}")
                top = pool_ids[canon]
                flags.append("trung-lap")
            copies = [c for c in pool_ids.values() if c.meta.get("same_as") == top.id]
            if copies and "trung-lap" not in flags:
                flags.append("trung-lap")
                notes += [f"Cùng nội dung cũng có ở {c.meta['title']}" for c in copies]
        cited = [top]
        if self.cfg.continuity and top.meta["kind"] == "quyet-dinh":
            # quyết định luôn đi kèm lý do, để người đến sau hiểu vì sao chứ không chỉ biết là gì
            cited += [c for c in pool_ids.values() if c.doc_id == top.doc_id and c.id != top.id
                      and c.id.endswith("#ly-do")]
        partner = top.meta.get("conflicts_with")
        if self.cfg.review and partner:
            for c in pool_ids.values():
                if c.doc_id == partner and c.section == top.section and self._readable(user, c):
                    cited.append(c)
                    flags.append("mau-thuan")
        lines = ["Các nguồn chưa thống nhất, cần người phụ trách xác nhận:"] if "mau-thuan" in flags else []
        for c in cited:
            prefix = ""
            if self.cfg.review and self.kb.docs[c.doc_id].status == "pending":
                prefix = "(Mới là đề xuất, chưa được duyệt) "
                flags.append("chua-duyet")
            elif self.cfg.review and self.kb.docs[c.doc_id].changed:
                prefix = "(Nguồn đã bị sửa sau lần duyệt gần nhất, cần người phụ trách xác nhận lại) "
                flags.append("da-sua")
            lines.append(prefix + c.text)
        cites = [self._cite(c) for c in cited]
        for n, ct in enumerate(cites, 1):
            owner = ct["owner"] + (f" (nhận bàn giao từ {', '.join(ct['previous_owners'])})" if ct["previous_owners"] else "")
            checked = f", duyệt bởi {ct['validated_by']}" if ct["validated_by"] else ""
            lines.append(f"Nguồn [{n}]: {ct['title']}, mục {ct['section']}. Hiệu lực {vn_date(ct['effective'])}. "
                         f"Phụ trách: {owner}{checked}.")
        lines += notes
        return Answer("\n".join(lines), cites, False, sorted(set(flags)), notes,
                      trace=[{"step": "Kết luận", "detail": "trả lời từ " + ", ".join(c.id for c in cited)}])
