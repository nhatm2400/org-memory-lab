"""Tạo trang demo tách Memory và Second Brain: web/demo-memory.html, mở bằng trình duyệt, không cần Python.

python tools/demo_memory.py

Memory là phần trợ lý AI tự nhớ theo từng người (lớp harness). Second Brain là tri thức chung của công ty, có phiên bản và
phân quyền. Trang so hai cách memory nhớ: chép nguyên câu trả lời, hoặc chỉ nhớ con trỏ rồi hỏi lại Second Brain.
Mọi câu trả lời là kết quả chạy thật trên bản sao tạm của kho dữ liệu giả lập; không gọi LLM, không đụng dữ liệu thật.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from demo_page import ROLE, shape  # noqa: E402
from oml.engine import PROPOSED, Engine  # noqa: E402
from oml.kb import DATA, KnowledgeBase  # noqa: E402
from oml.memory import COPY, POINTER, Memory  # noqa: E402

OUT = ROOT / "web" / "demo-memory.html"
FREEZE = "Sau mấy giờ chiều thứ Sáu thì không được triển khai lên production?"
FREEZE_AGAIN = "Chiều thứ Sáu sau mấy giờ thì không được triển khai production?"
PROJECT = "Dự án X đang ở giai đoạn nào?"


def v2(a):
    return "14 giờ" in a.text and "15 giờ" not in a.text


# (tiêu đề, người hỏi, câu hỏi, sự kiện trước câu hỏi, thế nào là đúng, chép nội dung đúng?, con trỏ đúng?, ý nghĩa)
STEPS = [
    ("Hỏi lần đầu, memory ghi nhớ", "lan", FREEZE, None, lambda a: "15 giờ" in a.text, True, True,
     "Lần đầu cả hai cách đều hỏi Second Brain và nhận bản đang áp dụng (V1: 15 giờ). Memory ghi lại để lần sau dùng."),
    ("Quy trình đổi, hỏi lại", "lan", FREEZE_AGAIN,
     ("Quy trình phát hành V2 được nạp vào Second Brain: khung đóng băng đổi từ 15 giờ thành 14 giờ.", "v2"),
     v2, False, True,
     "Bản chép trong memory không biết quy trình đã đổi nên vẫn nói 15 giờ. Con trỏ hỏi lại Second Brain nên ra 14 giờ."),
    ("Đang được chia sẻ tài liệu thì hỏi được", "an", PROJECT, None, lambda a: not a.refused, True, True,
     "An được chia sẻ báo cáo dự án X nên cả hai cách đều trả lời. Memory của An ghi lại."),
    ("Bị thu hồi quyền, hỏi lại", "an", PROJECT,
     ("Minh thu hồi quyền chia sẻ báo cáo dự án X của An.", "revoke"), lambda a: a.refused, False, True,
     "Bản chép vẫn đưa nội dung dự án X cho người đã bị rút quyền: rò rỉ. Con trỏ hỏi lại Second Brain bằng danh tính "
     "của An lúc này nên bị từ chối."),
    ("Memory của người này không sang người khác", "lan", PROJECT,
     ("Minh (thành viên dự án X) vừa hỏi câu này và memory của Minh đã ghi lại câu trả lời.", "minh"),
     lambda a: a.refused, True, True,
     "Lan hỏi đúng câu Minh đã hỏi nhưng không nhận được gì từ memory của Minh, ở cả hai cách: memory tách theo người."),
]


def build() -> list[dict]:
    tmp = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(DATA / "docs", tmp / "docs")
        shutil.copytree(DATA / "incoming", tmp / "incoming")
        shutil.copy(DATA / "users.json", tmp / "users.json")
        kb = KnowledgeBase(tmp / "demo.db", data_dir=tmp)
        engine = Engine(kb, PROPOSED)
        mems = {m: Memory(engine, m) for m in (COPY, POINTER)}
        out = []
        for title, user, q, event, good, copy_ok, pointer_ok, why in STEPS:
            if event and event[1] == "v2":
                kb.record("thao", "capture", path="incoming/qt-phat-hanh-v2.md")
            elif event and event[1] == "revoke":
                kb.record("minh", "revoke_share", user="an", doc="du-an-x")
            elif event and event[1] == "minh":
                for mem in mems.values():
                    assert not mem.ask("minh", q)[0].refused
            cols = {}
            for mode, expect in ((COPY, copy_ok), (POINTER, pointer_ok)):
                ans, from_memory = mems[mode].ask(user, q)
                ok = good(ans)
                assert ok == expect, f"kết quả khác kịch bản ở: {title} ({mode})"
                cols[mode] = shape(ans) | {"from_memory": from_memory, "ok": ok}
            out.append({"title": title, "who": ROLE[user], "q": q, "event": event[0] if event else "", "why": why,
                        "copy": cols[COPY], "pointer": cols[POINTER]})
        kb.db.close()
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    steps = build()
    for n, s in enumerate(steps, 1):
        print(f"{n}. {s['title']}: chép nội dung {'ĐÚNG' if s['copy']['ok'] else 'SAI'}, "
              f"con trỏ {'ĐÚNG' if s['pointer']['ok'] else 'SAI'}")
    page = (ROOT / "web" / "demo-memory-template.html").read_text(encoding="utf-8")
    OUT.write_text(page.replace("/*STEPS*/[]", json.dumps(steps, ensure_ascii=False).replace("</", "<\\/")),
                   encoding="utf-8")
    print(f"Đã ghi {OUT} ({len(steps)} bước). Mở tệp bằng trình duyệt.")


if __name__ == "__main__":
    main()
