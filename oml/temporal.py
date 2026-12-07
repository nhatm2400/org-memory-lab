"""Đọc mốc thời gian trong câu hỏi ('năm 2025', 'tháng 3/2026', 'tháng 3 năm 2026', 'trước ngày 01/06/2026',
'năm ngoái', 'tháng trước')."""
import calendar
import re
from datetime import date, timedelta

from .text import norm

# Từ gợi ý câu hỏi về quá khứ mà parse_as_of không đổi được thành ngày; engine báo cho người hỏi thay vì im lặng.
VAGUE_PAST = re.compile(r"hồi |trước đây|trước kia|lúc trước|ngày xưa|năm kia|quý trước|tuần trước")


def parse_as_of(question: str, today: date | None = None) -> tuple[date | None, str | None]:
    q = norm(question)
    m = re.search(r"(trước )?ngày (\d{1,2})/(\d{1,2})/(\d{4})", q)
    if m:
        d = date(int(m[4]), int(m[3]), int(m[2]))
        return (d - timedelta(days=1) if m[1] else d), m[0]
    m = re.search(r"(trước )?tháng (\d{1,2})(?:/| năm )(\d{4})", q)  # xét trước mẫu 'năm 2026' để không nuốt mất tháng
    if m and 1 <= int(m[2]) <= 12:
        y, mo = int(m[3]), int(m[2])
        if m[1]:
            return date(y, mo, 1) - timedelta(days=1), m[0]
        return date(y, mo, calendar.monthrange(y, mo)[1]), m[0]
    m = re.search(r"(trước )?(?:năm|hồi|trong năm) (\d{4})", q)
    if m:
        y = int(m[2])
        return (date(y, 1, 1) - timedelta(days=1) if m[1] else date(y, 12, 31)), m[0]
    if today:
        m = re.search(r"năm ngoái|năm trước", q)
        if m:
            return date(today.year - 1, 12, 31), m[0]
        m = re.search(r"tháng trước", q)
        if m:
            return today.replace(day=1) - timedelta(days=1), m[0]
    return None, None


def vague_past(question: str) -> str | None:
    m = VAGUE_PAST.search(norm(question))
    return m[0].strip() if m else None
