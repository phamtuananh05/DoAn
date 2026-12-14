"""Tiền xử lý văn bản tiếng Việt cho TF-IDF (04-goi-y.md mục 3.2, 8).

- Chuẩn hóa Unicode NFC: văn bản từ CSV, form, ô tìm kiếm có thể ở dạng NFD (dấu tách rời),
  nếu không chuẩn hóa thì cùng một chữ thành hai token khác nhau.
- Chữ thường (casefold), thay dấu câu và ký tự đặc biệt bằng khoảng trắng, gộp khoảng trắng.
- Bộ CB giữ dấu thanh ("tâm" khác "tầm", "tấm"); bộ tìm kiếm bỏ dấu, khớp `unaccent`.
- Từ dừng chỉ loại ở **mô tả sách** (tên sách, tác giả, thể loại, NXB giữ nguyên), loại trước
  khi tạo n-gram; từ dừng nhiều âm tiết được xử lý trước từ ngắn.
"""

import re
import unicodedata
from functools import cache
from pathlib import Path

STOPWORDS_FILE = Path(__file__).resolve().parent / "data" / "vi_stopwords.txt"

# Mọi ký tự không phải chữ hoặc số (Unicode); "_" thuộc \w nên tách riêng
_NON_WORD = re.compile(r"[\W_]+")


def strip_accents(text: str) -> str:
    """Bỏ dấu tiếng Việt như `unaccent` của PostgreSQL: "Đắc Nhân Tâm" → "Dac Nhan Tam"."""
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", without_marks.replace("đ", "d").replace("Đ", "D"))


def normalize_text(
    text: str | None, *, accentless: bool = False, remove_stopwords: bool = False
) -> str:
    """Chuẩn hóa một đoạn văn bản thành các âm tiết cách nhau một khoảng trắng.

    `accentless`: bỏ dấu (bộ tìm kiếm). `remove_stopwords`: loại từ dừng (chỉ dùng cho mô tả).
    """
    text = unicodedata.normalize("NFC", text or "").casefold()
    text = " ".join(_NON_WORD.sub(" ", text).split())
    if remove_stopwords and text:
        text = _stopword_pattern().sub(" ", f" {text} ")
        text = " ".join(text.split())
    if accentless:
        text = strip_accents(text)
    return text


def split_words(text: str | None) -> list[str]:
    """Tách âm tiết giữ nguyên dấu và chữ hoa (NFC, bỏ dấu câu).

    Cùng cách tách với `normalize_text`, nên âm tiết thứ i ở đây ứng với âm tiết thứ i của bản
    đã chuẩn hóa: dùng để lấy lại dạng hiển thị của một cụm đã so khớp ("Harry Potter").
    """
    return _NON_WORD.sub(" ", unicodedata.normalize("NFC", text or "")).split()


@cache
def load_stopwords() -> tuple[str, ...]:
    """Danh sách từ dừng (có dấu, đã chuẩn hóa, không trùng), cụm dài trước."""
    words = set()
    for line in STOPWORDS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            word = normalize_text(line)
            if word:
                words.add(word)
    return tuple(sorted(words, key=lambda w: (-len(w.split()), w)))


@cache
def _stopword_pattern() -> re.Pattern:
    """Regex khớp từ dừng theo ranh giới âm tiết (khoảng trắng hai bên), cụm dài trước.

    Bộ tìm kiếm cũng loại từ dừng trên văn bản **còn dấu** rồi mới bỏ dấu (tương đương danh
    sách từ dừng đã bỏ dấu, mục 8), nên "đã" không xóa nhầm "da" trong "da thịt".
    """
    alternatives = "|".join(re.escape(w) for w in load_stopwords())
    # Lookahead cho khoảng trắng phía sau để hai từ dừng liền nhau đều bị loại
    return re.compile(rf" (?:{alternatives})(?= )")
