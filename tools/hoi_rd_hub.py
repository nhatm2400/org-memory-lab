"""Hỏi dự phòng trên thẻ R&D Hub thật, không cần Thổ Thần hay màn theo dõi.

python tools/hoi_rd_hub.py --export E:/FPTU/PRJ/Appota/rd-hub-export-thu.json --user lan "Tăng trưởng GDP của Việt Nam và Thái Lan là bao nhiêu?"

Nạp tệp do worker/export_cards.py (agentlize-headquarters) xuất vào một kho tạm cùng tài liệu mẫu, hỏi bằng cấu hình
de-xuat, in câu trả lời, nguồn và cờ. Không đụng data/state.db; ngày hệ thống mặc định là hôm nay để bài tháng 12 có hiệu lực.
"""
import argparse
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from oml import rd_hub  # noqa: E402
from oml.engine import PROPOSED, Engine  # noqa: E402
from oml.kb import DATA, KnowledgeBase  # noqa: E402


def ask(export: str, user: str, question: str, today: date) -> tuple:
    tmp = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(DATA / "docs", tmp / "docs")
        shutil.copy(DATA / "users.json", tmp / "users.json")
        kb = KnowledgeBase(tmp / "hoi.db", data_dir=tmp)
        kb.record("he-thong", "set_today", date=today.isoformat())
        count = rd_hub.sync(kb, rd_hub.load_export(export), tmp / "rd-hub")
        ans = Engine(kb, PROPOSED).ask(user, question)
        kb.db.close()
        return count, ans
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Hỏi Second Brain trên tệp xuất R&D Hub, kho tạm")
    p.add_argument("question")
    p.add_argument("--export", required=True, help="tệp JSON do worker/export_cards.py xuất")
    p.add_argument("--user", required=True, help="mã người hỏi trong data/users.json, ví dụ lan")
    p.add_argument("--today", type=date.fromisoformat, default=date.today())
    p.add_argument("--trace", action="store_true", help="in các bước xử lý")
    a = p.parse_args(argv)
    count, ans = ask(a.export, a.user, a.question, a.today)
    print(f"Đã nạp {count['nap_moi']} bài R&D Hub vào kho tạm.\n")
    print(ans.text)
    print("Cờ:", ", ".join(ans.flags) or "không có")
    if a.trace:
        for step in ans.trace:
            print(f"- {step['step']}: {step['detail']}")


if __name__ == "__main__":
    main()
