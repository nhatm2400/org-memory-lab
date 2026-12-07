"""Đọc một nguồn tri thức: phần đầu 'khóa: giá trị', dòng '---', rồi các mục '## '. Kiểm lược đồ metadata."""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .text import slug

SOURCE_TYPES = {"tai-lieu": "Tài liệu", "chat": "Hội thoại", "hop": "Biên bản họp", "crm": "CRM",
                "log": "Log", "ca-nhan": "Ghi chú cá nhân", "rd-hub": "Bài R&D Hub"}
KINDS = {"su-kien": "Sự kiện", "quyet-dinh": "Quyết định", "quy-trinh": "Quy trình", "gia-thuyet": "Giả thuyết",
         "bai-hoc": "Bài học", "chinh-sach": "Chính sách", "kien-thuc": "Kiến thức"}
REQUIRED = ("id", "title", "source", "kind", "owner", "effective", "access")
ROLES = ("nhan-vien", "truong-phong", "giam-doc", "lanh-dao")  # thứ tự từ thấp đến cao
# access = các điều kiện nối bằng "+" (phải thỏa hết); nhiều phương án nối bằng "|" (thỏa một là đủ)
_TERM = rf"(all|(dept|group|unit):[a-z0-9-]+|role:({'|'.join(ROLES)}))"
ACCESS_RE = re.compile(rf"^{_TERM}(\+{_TERM})*(\|{_TERM}(\+{_TERM})*)*$")


@dataclass(frozen=True)
class Chunk:
    id: str            # "<doc_id>#<muc>", dùng làm mã trích dẫn
    doc_id: str
    section: str
    text: str
    meta: dict = field(hash=False, compare=False)


def parse(raw: str) -> tuple[dict, list[tuple[str, str]]]:
    head, sep, body = raw.replace("\r\n", "\n").partition("\n---\n")
    if not sep:
        raise ValueError("thiếu dòng '---' ngăn phần đầu và nội dung")
    meta = {}
    for line in head.strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    for k in REQUIRED:
        if not meta.get(k):
            raise ValueError(f"thiếu trường '{k}'")
    if meta["source"] not in SOURCE_TYPES:
        raise ValueError(f"source '{meta['source']}' không hợp lệ")
    if meta["kind"] not in KINDS:
        raise ValueError(f"kind '{meta['kind']}' không hợp lệ")
    if not ACCESS_RE.match(meta["access"]):
        raise ValueError(f"access '{meta['access']}' không hợp lệ")
    for k in ("effective", "retain_until"):
        if k in meta:
            date.fromisoformat(meta[k])
    sections = []
    for part in re.split(r"^## ", body, flags=re.M)[1:]:
        title, _, text = part.partition("\n")
        sections.append((title.strip(), text.strip()))
    if not sections:
        raise ValueError("không có mục '## ' nào")
    return meta, sections


def load(path: Path) -> tuple[dict, list[Chunk], str]:
    raw = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")  # mã băm không đổi khi Windows đổi kiểu xuống dòng
    try:
        meta, sections = parse(raw)
    except ValueError as e:
        raise ValueError(f"{Path(path).name}: {e}") from None
    chunks = [Chunk(f"{meta['id']}#{slug(t)}", meta["id"], t, text, meta) for t, text in sections]
    return meta, chunks, hashlib.sha256(raw.encode("utf-8")).hexdigest()
