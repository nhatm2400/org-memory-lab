"""BM25 tối giản, không cần thư viện ngoài. Tách từ theo âm tiết.

Có hai chỉ mục: có dấu và đã bỏ dấu. Câu hỏi gõ không dấu (toàn ký tự ASCII) được so trên chỉ mục bỏ dấu.
"""
import math
from collections import Counter

from .text import PLAIN_STOPWORDS, STOPWORDS, strip_accents, tokenize


class _Index:
    def __init__(self, texts: list[str]):
        self.docs = [Counter(tokenize(t)) for t in texts]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        n = len(self.docs)
        df = Counter(tok for d in self.docs for tok in d)
        self.idf = {tok: math.log(1 + (n - f + 0.5) / (f + 0.5)) for tok, f in df.items()}


class BM25:
    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.accented = _Index(texts)
        self.plain = _Index([strip_accents(t) for t in texts])
        self.docs = self.accented.docs
        self.k1, self.b = k1, b

    def _view(self, query: str):
        # shortcut: câu toàn ASCII coi là gõ không dấu; từ khác nghĩa trùng mặt chữ sau khi bỏ dấu có thể khớp nhầm,
        # nâng cấp bằng bước thêm dấu tự động hoặc tìm theo ngữ nghĩa khi bộ câu hỏi thật cho thấy cần
        return (self.plain, PLAIN_STOPWORDS) if query.isascii() else (self.accented, STOPWORDS)

    def score(self, query: str, i: int) -> float:
        ix, _ = self._view(query)
        d, s = ix.docs[i], 0.0
        for tok in set(tokenize(query)):
            tf = d.get(tok, 0)
            if tf:
                s += ix.idf[tok] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * ix.lens[i] / ix.avg))
        return s

    def coverage(self, query: str, i: int) -> float:
        """Tỉ lệ từ nội dung (đã bỏ từ dừng) của câu hỏi có trong đoạn; thấp thì coi là thiếu bằng chứng."""
        ix, stop = self._view(query)
        q = {t for t in tokenize(query) if t not in stop}
        return len(q & ix.docs[i].keys()) / max(len(q), 1)

    def search(self, query: str, k: int, candidates) -> list[tuple[int, float]]:
        scored = [(i, self.score(query, i)) for i in candidates]
        return sorted((x for x in scored if x[1] > 0), key=lambda x: -x[1])[:k]
