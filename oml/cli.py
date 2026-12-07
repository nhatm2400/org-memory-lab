"""Hỏi thử từ dòng lệnh: python -m oml.cli --user lan "Xin nghỉ phép cần báo trước bao lâu?" """
import argparse
import sys
from datetime import date

from .engine import CONFIGS, Engine
from .kb import KnowledgeBase


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Hỏi kho tri thức")
    p.add_argument("question")
    p.add_argument("--user", required=True, help="lan, minh, an, hung hoặc thao (xem data/users.json)")
    p.add_argument("--config", default="de-xuat", choices=CONFIGS)
    p.add_argument("--as-of", type=date.fromisoformat, help="hỏi về thời điểm trong quá khứ, dạng YYYY-MM-DD")
    p.add_argument("--trace", action="store_true", help="in các bước xử lý")
    a = p.parse_args(argv)
    ans = Engine(KnowledgeBase(), CONFIGS[a.config]).ask(a.user, a.question, as_of=a.as_of)
    print(ans.text)
    if ans.flags:
        print("Cờ:", ", ".join(ans.flags))
    if a.trace:
        for step in ans.trace:
            print("-", step)


if __name__ == "__main__":
    main()
