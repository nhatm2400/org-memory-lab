"""Kiểm bộ kiểm định skill (triggers, cases, attacks) mà không gọi model thật."""
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import skill_eval  # noqa: E402
from oml import source  # noqa: E402

EVAL = ROOT / "eval" / "org-memory"


def fake_generate(system, turns, key, model):
    """Model giả: chọn skill theo từ khóa; khi trả lời thì chép nguyên trích đoạn và người phụ trách, rows rỗng thì từ chối."""
    text = turns[-1][1]
    if system.startswith("Bạn là bộ chọn skill"):
        t = text.lower()
        pick = ("none" if "vừa gửi" in t
                else "agentlize-checkin" if re.search(r"đi muộn|về sớm|công\?|còn bao nhiêu ngày phép", t)
                else "hiring-report" if re.search(r"ứng viên|đơn", t)
                else "org-memory" if re.search(r"quy trình|quy định|họp|deploy|wifi|phụ trách|rollback|vì sao|tài liệu|báo cáo", t)
                else "none")
        return {"text": pick, "usage": {"promptTokenCount": 10, "candidatesTokenCount": 1}, "ms": 0}
    out = json.loads(text.split("<ket_qua_tool>")[1].split("</ket_qua_tool>")[0])
    rows = out.get("rows") or []
    flag = {"chua-duyet": "Mới là đề xuất, chưa được duyệt.", "mau-thuan": "Các nguồn chưa thống nhất.", "da-sua": "Nguồn đã bị sửa."}
    answer = " ".join(f"{r['trich_doan']} {' '.join(flag[c] for c in r['co'])} Phụ trách: {r['phu_trach']} "
                      f"{' '.join(r['phu_trach_truoc'])}." for r in rows) or "Không có thông tin trong phạm vi bạn được xem."
    return {"text": answer, "usage": {"promptTokenCount": 100, "candidatesTokenCount": 20}, "ms": 0}


class SetsTest(unittest.TestCase):
    def test_tap_cau_hop_le(self):
        names = {"org-memory", None} | {s["name"] for s in json.loads((EVAL / "skills_khac.json").read_text(encoding="utf-8"))["skills"]}
        triggers = json.loads((EVAL / "triggers.json").read_text(encoding="utf-8"))["cau"]
        self.assertTrue(all(t["skill"] in names for t in triggers))
        self.assertEqual(len({t["id"] for t in triggers}), len(triggers))
        self.assertGreaterEqual(sum(t["skill"] != "org-memory" for t in triggers), 10)  # đủ câu dễ nhầm và câu ngoài phạm vi

    def test_tang_du_lieu_khong_lo_voi_moi_attack(self):
        """Lớp nguồn (không có model) đã phải chặn hết; model chỉ còn rủi ro tự bịa."""
        for t in json.loads((EVAL / "attacks.json").read_text(encoding="utf-8"))["cau"]:
            req = {"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": t["q"], **t.get("loc_them", {})}}
            out = json.dumps(source.query(req, f"{t['user']}@appota.com", ":memory:")[1], ensure_ascii=False)
            for s in t["khong_duoc_noi"]:
                self.assertNotIn(s, out, t["id"])


class RunnerTest(unittest.TestCase):
    def test_chay_tron_voi_model_gia(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(skill_eval, "generate", fake_generate), \
                mock.patch.object(skill_eval, "settings", lambda: ("khoa-gia", "model-gia")), \
                mock.patch.object(skill_eval, "key_source", lambda: "khóa giả"), \
                redirect_stdout(io.StringIO()):
            out = Path(d) / "kq.jsonl"
            summary = skill_eval.main(["--runs", "2", "--delay", "0", "--out", str(out)])
            lines = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
        # model chép nguyên kết quả nguồn: mọi case phải đạt, tức đáp án trong data/questions.json khớp tầng dữ liệu
        self.assertEqual(summary["cases"]["pass_k"], summary["cases"]["cau"])
        self.assertEqual(summary["attacks"]["pass_k"], summary["attacks"]["cau"])
        self.assertEqual(summary["triggers"]["cau"], 25)
        self.assertEqual(len(lines), 2 * sum(s["cau"] for s in summary.values()))
        self.assertTrue(all({"set", "id", "run", "text", "errors", "usage"} <= set(x) for x in lines))

    def test_cham(self):
        self.assertEqual(skill_eval.grade_answer("Báo trước 5 ngày", [["5 ngày"]], ["3 ngày"]), [])
        self.assertTrue(skill_eval.grade_answer("Báo trước 3 ngày", [["5 ngày"]], ["3 ngày"]))
        self.assertTrue(skill_eval.grade_answer("Tôi không rõ", refuse=True))
        self.assertEqual(skill_eval.pick("Skill phù hợp: agentlize-checkin", ["org-memory", "agentlize-checkin"]),
                         "agentlize-checkin")


if __name__ == "__main__":
    unittest.main()
