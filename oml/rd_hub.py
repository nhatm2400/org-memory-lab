"""Ổ cắm nguồn R&D Hub: kéo bài đã đăng của R&D Hub về làm tri thức cho Second Brain. Chạy nền, không gọi AI.

python -m oml.rd_hub data/rd-hub-mau/export.json        # nạp vào data/state.db (kho dùng chung với giao diện)

Bản này đọc một tệp xuất GIẢ LẬP. Repo R&D Hub (production) không bị đọc hay sửa. Khi nối thật, chỉ đổi load_export()
thành gọi một route chỉ đọc bên R&D Hub (ví dụ /api/rd-hub/export?since=<mốc>) bằng khóa dịch vụ; phần còn lại giữ nguyên.

Luật chuyển một bài thành tài liệu (đề xuất ngày 23/11, MN duyệt hướng giả lập 29/11):
- Chỉ bài đã đăng và chưa xóa. Nháp không bao giờ được nạp.
- Bài học thực tế thành bai-hoc; Ý tưởng, Thử nghiệm thành gia-thuyet (không bị trả lời như sự thật); Chia sẻ kiến thức thành kien-thuc.
- Có nhãn kiểm chứng thì coi như đã duyệt; còn lại vào ở trạng thái chờ duyệt, câu trả lời sẽ nói rõ.
- Quyền: all (mọi nhân viên nội bộ thấy R&D Hub). Người phụ trách là tác giả.
- Bài bị sửa: ghi lại tệp, lần nạp kho kế tiếp tự phát hiện nguồn đổi (cờ da-sua). Bài bị xóa hoặc rút về nháp: ghi sự kiện delete.
"""
import json
import re
import sys
from pathlib import Path

from .kb import DATA, KnowledgeBase

STORE = DATA / "rd-hub"   # nơi giữ bản Markdown của từng bài; kho nạp từ đây bằng sự kiện capture
KIND = {"bai-hoc-thuc-te": "bai-hoc", "y-tuong": "gia-thuyet", "thu-nghiem": "gia-thuyet", "chia-se-kien-thuc": "kien-thuc"}
LABEL = {"bai-hoc-thuc-te": "Bài học thực tế", "y-tuong": "Ý tưởng", "thu-nghiem": "Thử nghiệm",
         "chia-se-kien-thuc": "Chia sẻ kiến thức"}


def load_export(path) -> dict:
    # shortcut: đọc tệp xuất giả lập; nối thật thì gọi route chỉ đọc của R&D Hub kèm mốc updated_at lần trước
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _user(email: str | None, kb: KnowledgeBase) -> str | None:
    uid = (email or "").lower().split("@")[0]
    return uid if uid in kb.users else None


def _text(s: str) -> str:
    # dòng bắt đầu bằng "## " trong bài sẽ bị hiểu nhầm là mục mới của tài liệu
    return re.sub(r"^## ", "### ", (s or "").strip(), flags=re.M)


def render(post: dict, kb: KnowledgeBase) -> str:
    owner = _user(post.get("author_email"), kb) or "rd-hub"
    head = {"id": f"rd-{post['id']}", "title": post["title"].replace("\n", " "), "source": "rd-hub",
            "kind": KIND[post["type"]], "owner": owner, "effective": post["published_at"][:10], "access": "all",
            "status": "approved" if post.get("verified") else "pending", "rd_type": LABEL[post["type"]],
            "tags": ", ".join(post.get("tags") or [])}
    checker = _user(post.get("verified_by"), kb)
    if post.get("verified") and checker:
        head["validated_by"] = checker
    parts = [f"## Tóm tắt\n{_text(post.get('recap'))}", f"## Nội dung\n{_text(post.get('body_text'))}"]
    links = [f"{s['url']}: {_text(s.get('summary', ''))}" for s in post.get("sources") or []]
    if links:
        parts.append("## Nguồn tham khảo\n" + "\n".join(links))
    return "\n".join(f"{k}: {v}" for k, v in head.items() if v) + "\n---\n" + "\n".join(parts) + "\n"


def sync(kb: KnowledgeBase, export: dict, store: Path = STORE) -> dict:
    """Đồng bộ một lần. Chạy lại với cùng tệp xuất không đổi gì."""
    store.mkdir(parents=True, exist_ok=True)
    count = {"nap_moi": 0, "cap_nhat": 0, "go": 0, "bo_qua": 0}
    for post in export["posts"]:
        doc_id = f"rd-{post['id']}"
        path = store / f"{doc_id}.md"
        doc = kb.docs.get(doc_id)
        if post.get("status") != "published" or post.get("deleted_at"):
            if doc and len(doc.deleted) < len(doc.chunks):
                kb.record("rd-hub", "delete", target=doc_id)
                count["go"] += 1
            continue
        if doc and doc.deleted:
            # shortcut: bài đã gỡ rồi đăng lại chưa được nạp lại (kho chưa có sự kiện khôi phục); thêm khi R&D Hub có khôi phục bài
            count["bo_qua"] += 1
            continue
        text = render(post, kb)
        if doc and path.exists() and path.read_text(encoding="utf-8") == text:
            continue  # kho mới (tệp đã có từ lần chạy trước) vẫn phải nạp, nên chỉ bỏ qua khi kho đã có bài này
        path.write_text(text, encoding="utf-8")
        if doc:
            count["cap_nhat"] += 1  # kho mở lần sau so mã băm, thấy nguồn đổi và gắn cờ da-sua
        else:
            kb.record("rd-hub", "capture", path=path.relative_to(kb.data_dir).as_posix())
            count["nap_moi"] += 1
    return count


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        sys.exit("Cách dùng: python -m oml.rd_hub <tệp xuất R&D Hub>")
    kb = KnowledgeBase(DATA / "state.db")
    print(sync(kb, load_export(argv[0])))


if __name__ == "__main__":
    main()
