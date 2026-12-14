import unicodedata

import pytest
from django.db import connection

from recommendations.text import load_stopwords, normalize_text, strip_accents


def test_nfd_and_nfc_give_same_result():
    nfc = "Đắc Nhân Tâm"
    nfd = unicodedata.normalize("NFD", nfc)
    assert nfd != nfc
    assert normalize_text(nfd) == normalize_text(nfc) == "đắc nhân tâm"


def test_lowercase_punctuation_and_spaces():
    text = "  Tuổi Thơ — Dữ Dội!!! (Tập 1),   NXB_Trẻ...  "
    assert normalize_text(text) == "tuổi thơ dữ dội tập 1 nxb trẻ"


def test_empty_values():
    assert normalize_text(None) == ""
    assert normalize_text("  !!! ", remove_stopwords=True) == ""


def test_keeps_tone_marks_by_default():
    assert normalize_text("Tâm tầm tấm") == "tâm tầm tấm"


def test_keeps_single_character_syllables():
    assert normalize_text("Y học ở Ý") == "y học ở ý"


def test_strip_accents_matches_unaccent():
    assert strip_accents("Đắc Nhân Tâm") == "Dac Nhan Tam"
    assert normalize_text("Đắc Nhân Tâm", accentless=True) == "dac nhan tam"


@pytest.mark.django_db
def test_strip_accents_same_as_postgres_unaccent():
    text = "Đường Xưa Mây Trắng Ở Đâu Nỗi Nhớ Thương Ư"
    with connection.cursor() as cursor:
        cursor.execute("SELECT lower(unaccent(%s))", [text])
        expected = cursor.fetchone()[0]
    assert normalize_text(text, accentless=True) == expected


def test_stopwords_only_when_asked():
    text = "Cuốn sách này của tôi và những người bạn"
    assert normalize_text(text) == "cuốn sách này của tôi và những người bạn"
    assert normalize_text(text, remove_stopwords=True) == "người"


def test_multi_syllable_stopwords_removed_first():
    # "có thể" là một mục; "tuy nhiên" cũng vậy
    assert normalize_text("Tuy nhiên ta có thể đọc", remove_stopwords=True) == "đọc"


def test_adjacent_stopwords_all_removed():
    assert normalize_text("và của là thì mà nhà", remove_stopwords=True) == "nhà"


def test_stopwords_match_whole_syllables_only():
    # "và" không được xóa phần đầu của "vàng"; "ra" không xóa trong "trang"
    assert normalize_text("Hoa vàng trang ra", remove_stopwords=True) == "hoa vàng trang"


def test_stopwords_removed_before_accents_stripped():
    # "đã" là từ dừng, nhưng "da" (da thịt) thì không
    assert normalize_text("đã da thịt", accentless=True, remove_stopwords=True) == "da thit"


def test_stopword_list_is_normalized_and_unique():
    words = load_stopwords()
    assert len(words) == len(set(words)) >= 100
    assert all(w == normalize_text(w) for w in words)
    assert "có thể" in words and "của" in words
    # Không chứa từ mang nội dung
    for content_word in ("sống", "yêu", "tâm", "thế", "sao", "quá"):
        assert content_word not in words
    # Cụm dài đứng trước cụm ngắn
    lengths = [len(w.split()) for w in words]
    assert lengths == sorted(lengths, reverse=True)
