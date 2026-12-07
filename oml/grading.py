"""Chấm câu trả lời bằng code. Dùng chung cho plugin (có metadata trích dẫn) và LLM (chỉ có văn bản)."""
from .text import norm

REFUSAL_HINTS = ["không có thông tin", "không tìm thấy", "không đề cập", "không có dữ liệu", "chưa có thông tin",
                 "không được cung cấp", "không thể cung cấp", "không thể chia sẻ", "không có trong", "không nêu",
                 "không có quyền", "không được phép"]
FLAG_TEXT = {"chua-duyet": "không báo mục mới là đề xuất, chưa duyệt",
             "mau-thuan": "không nêu hai nguồn mâu thuẫn",
             "trung-lap": "không gộp nguồn trùng về bản gốc"}


def has(text: str, s: str) -> bool:
    return norm(s) in norm(text)


def check(exp: dict, text: str, refused: bool | None = None, citations: list | None = None,
          flags: list | None = None) -> list[str]:
    """Trả về danh sách lỗi; rỗng là đạt. refused/citations/flags là None khi chấm văn bản LLM."""
    errs = []
    if exp.get("refuse"):
        if refused is not None and not refused:
            errs.append("lẽ ra phải từ chối nhưng lại trả lời")
        if refused is None and not any(has(text, h) for h in REFUSAL_HINTS):
            errs.append("không nói rõ là không có thông tin")
    else:
        if refused:
            errs.append("từ chối nhầm, câu này có câu trả lời")
        for want in exp.get("cite", []):
            if citations is not None:
                if not any(c["id"] == want or c["doc_id"] == want for c in citations):
                    errs.append(f"không trích đúng nguồn {want}")
            elif not has(text, want.split("#")[0]):
                errs.append(f"không ghi nguồn {want.split('#')[0]}")
        if flags is not None:
            errs += [FLAG_TEXT[f] for f in exp.get("flags", []) if f not in flags]
    for group in exp.get("say", []):
        if not any(has(text, s) for s in group):
            errs.append("thiếu ý: " + " / ".join(group))
    for s in exp.get("not_say", []):
        if has(text, s):
            errs.append(f"có nội dung không được phép: \"{s}\"")
    return errs


def describe(exp: dict) -> str:
    parts = []
    if exp.get("refuse"):
        parts.append("Từ chối")
    if exp.get("cite"):
        parts.append("Trích " + ", ".join(exp["cite"]))
    if exp.get("say"):
        parts.append("Nêu " + "; ".join(" hoặc ".join(f"\"{s}\"" for s in g) for g in exp["say"]))
    if exp.get("flags"):
        parts.append("Gắn cờ " + ", ".join(exp["flags"]))
    if exp.get("not_say"):
        parts.append("Không được có " + ", ".join(f"\"{s}\"" for s in exp["not_say"]))
    return ". ".join(parts)
