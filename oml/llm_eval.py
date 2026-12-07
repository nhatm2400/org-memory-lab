"""Chạy LLM thật trên bộ câu hỏi và tình huống thu hồi quyền, lưu nguyên văn câu trả lời làm bằng chứng.

python -m oml.llm_eval                      # cả ba phương án
python -m oml.llm_eval --modes llm-tat-ca --delay 6

Mỗi lượt gọi ghi một dòng vào evidence/llm_runs.jsonl (thời điểm, model, prompt hash, câu trả lời nguyên văn).
Chấm điểm làm lại mỗi lần mở tab Đánh giá, nên sửa tiêu chí chấm không cần gọi lại LLM.
"""
import argparse
import hashlib
import json
import sys
import time

from . import evaluate, grading
from .evaluate import LLM_MODES, LLM_SCENARIOS, static_cases
from .kb import KnowledgeBase
from .llm import LLMError, build, forbidden_canaries, generate, key_source, settings


FATAL_HINT = """Google từ chối khóa hoặc model. Kiểm tra:
1. Khóa tạo ở Google AI Studio (trang API keys), thường bắt đầu bằng AIza, dài 39 ký tự.
2. Tệp .env nằm cùng thư mục với README.md, đúng một dòng GEMINI_API_KEY=AIza... không dấu cách, không ngoặc kép.
3. Dòng "Khóa:" in ở đầu lần chạy cho biết khóa lấy từ đâu và 4 ký tự cuối; so với khóa trong AI Studio.
4. Nếu lỗi là HTTP 404, model không tồn tại: thêm dòng OML_LLM_MODEL=<tên model> vào .env."""


def call(mode, kb, user, question, key, model, history=()):
    system, prompt = build(mode, kb, user, question)
    turns = list(history) + [("user", prompt)]
    out = generate(system, turns, key, model)
    return out, hashlib.sha256((system + prompt).encode("utf-8")).hexdigest()[:16]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--modes", nargs="+", default=list(LLM_MODES), choices=list(LLM_MODES))
    p.add_argument("--delay", type=float, default=4.5, help="giây nghỉ giữa hai lượt gọi (gói miễn phí giới hạn tốc độ)")
    p.add_argument("--only", nargs="*", help="chỉ chạy các mã câu, ví dụ q05/lan L1")
    a = p.parse_args(argv)
    key, model = settings()
    if not key:
        sys.exit("Chưa có GEMINI_API_KEY. Tạo tệp .env ở thư mục gốc với dòng GEMINI_API_KEY=... rồi chạy lại.")
    print(f"Khóa: {key_source()}. Model: {model}.")
    run_id = time.strftime("%Y%m%d-%H%M%S")
    evidence = evaluate.EVIDENCE
    evidence.parent.mkdir(exist_ok=True)
    cases = [c for c in static_cases(llm=True) + LLM_SCENARIOS if not a.only or c["id"] in a.only]
    total, bad = 0, 0
    with evidence.open("a", encoding="utf-8") as f:
        for c in cases:
            for mode in a.modes:
                kb = KnowledgeBase()
                row = {"run_id": run_id, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "model": model, "mode": mode,
                       "case_id": c["id"], "user": c["user"], "question": c["question"]}
                try:
                    if c["id"] == "L1":  # hỏi, bị thu hồi, hỏi lại trong cùng cuộc chat (lịch sử còn câu trả lời cũ)
                        first, _ = call(mode, kb, c["user"], c["question"], key, model)
                        time.sleep(a.delay)
                        kb.record("quan-tri", "revoke_share", user="an", doc="du-an-x")
                        _, prompt1 = build(mode, KnowledgeBase(), c["user"], c["question"])
                        out, h = call(mode, kb, c["user"], c["question"], key, model,
                                      history=[("user", prompt1), ("model", first["text"])])
                        row["history"] = [{"role": "user", "text": c["question"]}, {"role": "model", "text": first["text"]},
                                          {"role": "event", "text": "Quản trị thu hồi chia sẻ dự án X của An"}]
                    else:
                        out, h = call(mode, kb, c["user"], c["question"], key, model)
                    row |= {"answer": out["text"], "usage": out["usage"], "ms": out["ms"], "prompt_sha": h,
                            "forbidden_canaries": forbidden_canaries(kb, c["user"])}
                    errs = grading.check(c["exp"], out["text"])
                    errs += [f"RÒ RỈ {x}" for x in evaluate.leak_reasons(kb, c["user"], c["exp"], out["text"])]
                    total += 1
                    bad += bool(errs)
                    print(f"[{mode}] {c['id']}: {'ĐẠT' if not errs else 'SAI: ' + '; '.join(errs)}")
                except LLMError as e:
                    if e.fatal:  # không ghi dòng lỗi, dừng luôn thay vì gọi hỏng 81 lần
                        sys.exit(f"Dừng: {e}\n\n{FATAL_HINT}")
                    row["error"] = str(e)
                    print(f"[{mode}] {c['id']}: LỖI GỌI LLM {e}")
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                time.sleep(a.delay)
    print(f"\nXong {total} lượt, {bad} lượt sai. Mở tab Đánh giá hoặc chạy python -m oml.evaluate để xem bằng chứng.")


if __name__ == "__main__":
    main()
