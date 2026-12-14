"""Memory của harness (trợ lý AI tự nhớ theo từng người), tách khỏi Second Brain (tri thức chung của công ty).

Hai cách nhớ để so sánh:
- chep-noi-dung: chép nguyên câu trả lời và trích dẫn; lần sau hỏi giống thì trả lại bản chép, không hỏi Second Brain.
- con-tro: chỉ nhớ con trỏ (mã đoạn tài liệu đã trích); lần nào cũng hỏi lại Second Brain bằng danh tính người hỏi lúc đó,
  nên luôn ra bản còn hiệu lực và quyền được kiểm lại.
"""
from .engine import Answer, Engine, Session
from .text import jaccard

COPY, POINTER = "chep-noi-dung", "con-tro"
SAME_QUESTION = 0.6  # shortcut: coi là cùng câu hỏi khi trùng từ khóa đủ nhiều; cần hiểu nghĩa thì đổi sang so embedding


class Memory:
    def __init__(self, engine: Engine, mode: str):
        if mode not in (COPY, POINTER):
            raise ValueError(f"chế độ memory không biết: {mode}")
        self.engine, self.mode = engine, mode
        self.notes: dict[str, list[dict]] = {}  # theo người dùng: memory của ai chỉ người đó dùng

    def ask(self, user: str, question: str) -> tuple[Answer, bool]:
        """Trả về (câu trả lời, True nếu lấy từ bản chép trong memory mà không hỏi Second Brain)."""
        notes = self.notes.setdefault(user, [])
        hit = next((n for n in notes if jaccard(n["question"], question) >= SAME_QUESTION), None)
        if hit and self.mode == COPY:
            return hit["answer"], True
        ans = self.engine.ask(user, question, Session())
        if not ans.refused:  # không nhớ lời từ chối
            if hit:
                notes.remove(hit)
            notes.append({"question": question, "answer": ans} if self.mode == COPY
                         else {"question": question, "pointer": [c["id"] for c in ans.citations]})
        return ans, False
