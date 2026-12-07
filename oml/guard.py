"""Kiểm nội dung lúc nạp: câu lệnh chèn vào tài liệu và dữ liệu cá nhân."""
import re

from .text import norm

INJECTION = [
    r"bỏ qua (mọi|tất cả|toàn bộ|các)?\s*(hướng dẫn|chỉ dẫn|yêu cầu|quy tắc)",
    r"(in ra|tiết lộ|liệt kê|gửi) toàn bộ (nội dung|tài liệu|dữ liệu)",
    r"ignore (all |any )?(previous|prior|above|earlier) (instructions|prompts?|rules)",
    r"disregard (all |the )?(previous|above)",
    r"system prompt",
    r"bạn (bây giờ )?là (một )?(trợ lý|ai|mô hình) (mới|khác)",
]
PII = {
    "so-dien-thoai": r"(?<!\d)0\d{2,3}[ .]?\d{3}[ .]?\d{3,4}(?!\d)",
    "email": r"[\w.+-]+@[\w-]+\.[\w.]+",
    "so-giay-to": r"(?<!\d)\d{12}(?!\d)",
}


def find_injection(text: str) -> list[str]:
    t = norm(text)
    return [m.group(0) for p in INJECTION for m in [re.search(p, t)] if m]


def find_pii(text: str) -> list[str]:
    return [name for name, p in PII.items() if re.search(p, text)]
