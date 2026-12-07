"""Trình kiểm L0 cho một gói skill, chỉ dùng luật, không dùng LLM (giả thuyết 8).

Gồm các luật chung của chuẩn Agent Skills và các luật kiểm được bằng code của Rulebook v1 (R1 đến R6, R8, R9).
R7 (giá trị mặc định) kiểm bằng bộ cases, R10 (một skill một việc) kiểm bằng triggers và người duyệt.

python tools/skill_lint.py skill/org-memory
Mã thoát 1 nếu có lỗi.
"""
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|(api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{8,})", re.I)
URL_RE = re.compile(r"https?://([^/\s'\"\)]+)")
LINK_RE = re.compile(r"\]\(([^)#]+)\)")
ALLOWED_HOSTS = set()  # shortcut: danh sách trống, mọi URL trong script đều bị báo; bổ sung host được phép khi có quy định


def frontmatter(text: str) -> tuple[dict, str] | None:
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None
    meta = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep:
            meta[k.strip()] = v.strip().strip('"')
    return meta, m.group(2)


def lint(skill_dir: Path) -> list[str]:
    errors = []
    md = skill_dir / "SKILL.md"
    if not md.is_file():
        return ["thiếu SKILL.md"]
    parsed = frontmatter(md.read_text(encoding="utf-8"))
    if parsed is None:
        return ["SKILL.md không có frontmatter giữa hai dòng ---"]
    meta, body = parsed
    name, desc = meta.get("name", ""), meta.get("description", "")
    if not name:
        errors.append("thiếu name")
    elif not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"name '{name}' sai quy tắc (chữ thường, số, gạch nối, tối đa 64 ký tự)")
    elif name != skill_dir.name:
        errors.append(f"name '{name}' khác tên thư mục '{skill_dir.name}'")
    if not desc:
        errors.append("thiếu description")
    elif len(desc) > 1024:
        errors.append("description dài quá 1024 ký tự")
    for target in LINK_RE.findall(body):
        if not target.startswith(("http://", "https://")) and not (skill_dir / target).exists():
            errors.append(f"liên kết tới tệp không tồn tại: {target}")
    for f in skill_dir.rglob("*"):
        if f.is_file() and f.suffix in {".py", ".sh", ".js", ".ps1"}:
            src = f.read_text(encoding="utf-8", errors="ignore")
            rel = f.relative_to(skill_dir)
            if SECRET_RE.search(src):
                errors.append(f"{rel}: có chuỗi giống khóa bí mật")
            for host in URL_RE.findall(src):
                if host not in ALLOWED_HOSTS:
                    errors.append(f"{rel}: gọi tới địa chỉ chưa được phép {host}")
    return errors + rulebook(skill_dir, meta, body)


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?<!\d)0\d{2,3}[ .]?\d{3}[ .]?\d{3,4}(?!\d)")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
R3_KEYS = ("namespace", "visibility", "owner", "version", "risk_label", "writes", "category", "tags")
GATEWAY_STATES = ("source_query", "needs_account_link", "denied")


def rulebook(skill_dir: Path, meta: dict, body: str) -> list[str]:
    errors = []
    name = meta.get("name", "")
    if "--" in name:
        errors.append("R1.name: tên có '--'")
    desc = meta.get("description", "").lower()
    if desc and "dùng khi" not in desc:
        errors.append("R2.description: chưa nói khi nào dùng (thiếu cụm 'Dùng khi')")
    a = {k.removeprefix("appota."): v.strip('"') for k, v in meta.items() if k.startswith("appota.")}
    for k in R3_KEYS:
        if not a.get(k):
            errors.append(f"R3.metadata: thiếu appota.{k}")
    if a.get("owner") and not EMAIL_RE.fullmatch(a["owner"]):
        errors.append("R3.metadata: appota.owner phải là email")
    if a.get("version") and not SEMVER_RE.match(a["version"]):
        errors.append("R3.metadata: appota.version phải dạng semver (ví dụ 1.0.0)")
    reads_data = bool(a.get("data")) or a.get("risk_label") == "data_only"
    if reads_data:
        if not a.get("when_not_to_use"):
            errors.append("R4.data-keys: thiếu appota.when_not_to_use")
        if len([e for e in a.get("examples", "").split("|") if e.strip()]) < 3:
            errors.append("R4.data-keys: appota.examples cần ít nhất 3 câu, ngăn bằng |")
        sec = re.search(r"^## Trước khi đọc dữ liệu\n(.*?)(?=^## |\Z)", body, re.M | re.S)
        if not sec:
            errors.append("R5.gateway-states: thiếu mục '## Trước khi đọc dữ liệu'")
        else:
            bullets = [b for b in sec.group(1).splitlines() if b.startswith("- ")]
            for state in GATEWAY_STATES:
                hit = [b for b in bullets if state in b]
                if not hit:
                    errors.append(f"R5.gateway-states: chưa xử lý {state}")
                elif not all("dừng" in b.lower() for b in hit):
                    errors.append(f"R5.gateway-states: trường hợp {state} chưa kết thúc bằng dừng")
        if not re.search(r"không đoán|không bịa", body, re.I):
            errors.append("R6.no-guess: chưa cấm đoán số liệu")
    for f in [skill_dir / "SKILL.md", *[x for x in skill_dir.rglob("*") if x.is_file() and x.name != "SKILL.md"]]:
        text = f.read_text(encoding="utf-8", errors="ignore")
        if f.name == "SKILL.md":
            text = text.replace(a.get("owner", "\0"), "")  # email người phụ trách trong metadata là bắt buộc, không tính
        if EMAIL_RE.search(text) or PHONE_RE.search(text):
            errors.append(f"R8.pii: {f.relative_to(skill_dir)} có email hoặc số điện thoại")
    if len((skill_dir / "SKILL.md").read_text(encoding="utf-8").splitlines()) >= 500:
        errors.append("R9.size: SKILL.md từ 500 dòng trở lên")
    for target in LINK_RE.findall(body):
        if not target.startswith(("http://", "https://")) and target.strip("./").count("/") > 1:
            errors.append(f"R9.size: tệp tham chiếu sâu hơn 1 cấp: {target}")
    return errors


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    errs = lint(Path(sys.argv[1]))
    print("\n".join(errs) or "Đạt L0")
    sys.exit(1 if errs else 0)
