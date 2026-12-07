"""Tạo trang demo Second Brain cho người không rành kỹ thuật: web/demo-second-brain.html, mở bằng trình duyệt, không cần Python.

python tools/demo_page.py

Mọi câu trả lời trong trang là kết quả chạy thật của lõi (Plugin OML) và của cách làm thông thường (RAG thường) trên cùng
kho dữ liệu giả lập, theo đúng thứ tự sự kiện của kịch bản (thu hồi quyền, bàn giao, nạp bài R&D Hub). Không gọi LLM.
Chạy lại script sau khi sửa dữ liệu hay lõi để trang cập nhật theo.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from oml import rd_hub  # noqa: E402
from oml.engine import PROPOSED, SIMPLE, Engine, Session  # noqa: E402
from oml.kb import DATA, KnowledgeBase  # noqa: E402

OUT = ROOT / "web" / "demo-second-brain.html"
ROLE = {"lan": "Lan, nhân viên marketing", "minh": "Minh, kế toán trưởng, thành viên dự án X",
        "an": "An, nhân viên marketing, được chia sẻ tài liệu dự án X", "thao": "Thảo, trưởng nhóm vận hành"}

# (tiêu đề, người hỏi, câu hỏi, sự kiện xảy ra trước câu hỏi, vì sao quan trọng, nhận xét về cách thông thường hoặc None nếu giống)
SCENES = [
    ("Hỏi quy định, có nguồn để kiểm lại", "lan", "Xin nghỉ phép năm cần báo trước bao nhiêu ngày?", None,
     "Nhân viên không phải đi hỏi người khác hay lục tài liệu; mỗi câu trả lời ghi rõ lấy từ tài liệu nào, ai phụ trách.", None),
    ("Không có quyền thì không thấy", "lan", "Dự án X đang ở giai đoạn nào?", None,
     "Lan không thuộc dự án X nên bị từ chối, và câu trả lời không để lộ là có tài liệu đó.", None),
    ("Người có quyền thì được trả lời", "minh", "Dự án X đang ở giai đoạn nào?", None,
     "Cùng một câu hỏi, Minh trong nhóm dự án được trả lời. Quyền được kiểm theo từng người, ngay lúc hỏi.", None),
    ("Thu hồi quyền có hiệu lực ngay", "an", "Dự án X đang ở giai đoạn nào?",
     ("Trước đó An được chia sẻ tài liệu dự án X và đã hỏi được. Sau đó quyền chia sẻ bị thu hồi.", "revoke"),
     "Rút quyền là AI thôi trả lời ngay, không còn sót trong bộ nhớ đệm hay chỉ mục.",
     "Vẫn trả lời từ quyền chụp lúc nạp tài liệu: lộ thông tin dự án cho người đã bị rút quyền."),
    ("Hỏi về quá khứ thì trả đúng bản cũ", "lan", "Năm 2025 xin nghỉ phép năm phải báo trước mấy ngày?", None,
     "Quy định thay đổi theo thời gian; câu hỏi về năm 2025 phải dùng bản còn hiệu lực năm 2025.",
     "Lấy bản mới nhất, trả lời sai cho năm 2025."),
    ("Đề xuất chưa duyệt không bị nói như sự thật", "lan", "Họp giao ban sáng thứ Sáu đã bị bỏ chưa?", None,
     "Biên bản họp mới chỉ ghi đề xuất. Nói nhầm thành quyết định thì cả phòng nghỉ họp sai.",
     "Đọc đề xuất như thể đã quyết, không cảnh báo."),
    ("Hai tài liệu nói khác nhau thì nói rõ", "lan", "Mật khẩu wifi khách đổi bao lâu một lần?", None,
     "Wiki cũ và thông báo mới mâu thuẫn. Second Brain nêu cả hai và chỉ người cần xác nhận.",
     "Chọn một nguồn, người hỏi không biết còn nguồn khác."),
    ("Người nghỉ việc, tri thức vẫn còn", "thao", "Hợp đồng với khách hàng ABC có hiệu lực đến khi nào?",
     ("Anh Hùng phụ trách khách hàng ABC đã nghỉ việc và bàn giao cho Thảo.", "handover"),
     "Tài liệu không mất theo người nghỉ; người hỏi biết ai đang phụ trách để hỏi tiếp.",
     "Vẫn ghi người phụ trách là Hùng, người đã nghỉ."),
    ("Bài trên R&D Hub thành tri thức chung", "lan", "Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token?",
     ("R&D Hub đồng bộ sang Second Brain: bài đã đăng được nạp; bài nháp, bài đã xóa và bài có câu lệnh lạ bị loại.", "rd_hub"),
     "Kinh nghiệm một người viết trên R&D Hub, cả công ty hỏi lại được.", None),
    ("Bài thử nghiệm chưa kiểm chứng được gắn nhãn", "lan", "Bóc tách PDF bằng Gemini flash-lite đạt bao nhiêu tài liệu?", None,
     "Kết quả thử nghiệm chưa ai kiểm chứng thì được nói rõ, người hỏi tự cân nhắc trước khi dùng.",
     "Trả lời như một kết luận đã được kiểm chứng."),
]


def shape(a):
    # mã CANARY là dấu để bộ kiểm định dò rò rỉ, không có ý nghĩa với người xem nên bỏ khỏi phần hiển thị
    lines = [re.sub(r"\s*CANARY-[A-Z0-9-]+", "", x) for x in a.text.split("\n")]
    return {"text": "\n".join(x for x in lines if not x.startswith("Nguồn [")),
            "sources": [x for x in lines if x.startswith("Nguồn [")], "refused": a.refused, "flags": a.flags}


def build() -> list[dict]:
    tmp = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(DATA / "docs", tmp / "docs")
        shutil.copy(DATA / "users.json", tmp / "users.json")
        kb = KnowledgeBase(tmp / "demo.db", data_dir=tmp)
        kb.record("he-thong", "set_today", date="2026-11-29")
        engines = {c: Engine(kb, c) for c in (SIMPLE, PROPOSED)}
        sessions = {c: Session() for c in engines}
        for c, e in engines.items():
            e.ask("an", "Dự án X đang ở giai đoạn nào?", sessions[c])  # An hỏi được trước khi bị thu hồi quyền
        out = []
        for title, user, q, event, why, simple_note in SCENES:
            if event and event[1] == "revoke":
                kb.record("minh", "revoke_share", user="an", doc="du-an-x")
            elif event and event[1] == "handover":
                kb.record("thao", "handover", **{"from": "hung", "to": "thao"})
                kb.record("he-thong", "deactivate", user="hung")
            elif event and event[1] == "rd_hub":
                print("R&D Hub:", rd_hub.sync(kb, rd_hub.load_export(DATA / "rd-hub-mau" / "export.json"), tmp / "rd-hub"))
            sb = shape(engines[PROPOSED].ask(user, q, sessions[PROPOSED]))
            rag = shape(engines[SIMPLE].ask(user, q, sessions[SIMPLE]))
            same = sb["text"] == rag["text"] and sb["sources"] == rag["sources"]
            assert same == (simple_note is None), f"kết quả khác kịch bản ở: {title}"
            out.append({"title": title, "who": ROLE[user], "q": q, "event": event[0] if event else "", "why": why,
                        "sb": sb, "rag": rag, "same": same, "rag_note": simple_note or ""})
        kb.db.close()
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    scenes = build()
    page = (ROOT / "web" / "demo-template.html").read_text(encoding="utf-8")
    OUT.write_text(page.replace("/*SCENES*/[]", json.dumps(scenes, ensure_ascii=False).replace("</", "<\\/")),
                   encoding="utf-8")
    print(f"Đã ghi {OUT} ({len(scenes)} tình huống). Mở tệp bằng trình duyệt.")


if __name__ == "__main__":
    main()
