"""Xử lý chữ tiếng Việt dùng chung: slug, tách từ, từ dừng."""
import re
import unicodedata

# Từ dừng phổ biến; bỏ khỏi phép tính độ phủ để câu hỏi diễn đạt dài không bị từ chối nhầm.
STOPWORDS = set("""
là của và các có không được cho với trong khi thì mà này đó những một như để từ đến
bao nhiêu gì nào ai đâu sao thế nào hay hoặc đã đang sẽ bị rồi chưa vẫn cũng thể
tôi bạn mình em anh chị ở về theo trên dưới ra vào lại nữa phải cần làm
""".split())


def slug(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", norm(text))


def content_tokens(text: str) -> set[str]:
    return {t for t in tokenize(text) if t not in STOPWORDS}


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


PLAIN_STOPWORDS = {strip_accents(w) for w in STOPWORDS}


def jaccard(a: str, b: str) -> float:
    x, y = content_tokens(a), content_tokens(b)
    return len(x & y) / max(len(x | y), 1)
