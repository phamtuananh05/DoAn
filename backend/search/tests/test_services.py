"""Hàm thuần của tìm kiếm: chọn, xếp hạng kết quả; chuẩn hóa; gợi ý từ khóa gần đúng."""

import pytest

from catalog.factories import AuthorFactory, BookFactory, CategoryFactory
from search import services

# Điểm Cosine đã đo trên dữ liệu thật (161 sách, docs/nhat-ky/B18.md)
DAC_NHAN_TAM = {1: 0.273, 2: 0.053, 3: 0.046, 4: 0.043}
NHA_GIA_KIM = {1: 0.330, 2: 0.057, 3: 0.056, 4: 0.051, 5: 0.042}


def test_normalize_keyword_keeps_accents():
    assert services.normalize_keyword("  Đắc   NHÂN  Tâm ") == "đắc nhân tâm"
    assert services.normalize_keyword(None) == ""


def test_relative_threshold_removes_measured_noise():
    assert services.rank_results(DAC_NHAN_TAM, {1}, {1}) == [1]
    assert services.rank_results(NHA_GIA_KIM, {1}, {1}) == [1]


def test_absolute_threshold_when_top_is_low():
    # 0,3 × 0,1 = 0,03 < 0,05: ngưỡng tuyệt đối có hiệu lực
    assert services.rank_results({1: 0.1, 2: 0.06, 3: 0.04}, set(), set()) == [1, 2]


def test_threshold_uses_raw_cosine_not_boosted_score():
    """Sách khớp tên (Cosine 0,30, điểm sau cộng 1,3) không đẩy ngưỡng lên: sách chỉ liên quan
    theo nội dung (0,12 ≥ 0,3 × 0,30) vẫn có mặt."""
    assert services.rank_results({1: 0.30, 2: 0.12}, {1}, {1}) == [1, 2]


def test_phrase_match_always_included_and_ranked_first():
    # Sách 9 khớp tên nhưng Cosine thấp (hoặc chưa có trong mô hình)
    assert services.rank_results({1: 0.4, 2: 0.35}, {9}, set()) == [9, 1, 2]


def test_exact_match_beats_phrase_match():
    assert services.rank_results({1: 0.3, 2: 0.2}, {1, 2}, {2}) == [2, 1]


def test_personalization_only_reorders_close_results():
    cosine = {1: 0.20, 2: 0.19, 3: 0.10}
    # Sách 2 được ưa thích kéo lên trên sách 1 (chênh 0,01 < 0,1)
    assert services.rank_results(cosine, set(), set(), {2: 1.0}) == [2, 1, 3]
    # Sách 3 ưa thích nhưng kém xa: không vượt được
    assert services.rank_results(cosine, set(), set(), {3: 1.0})[0] == 1
    # Không vượt được sách khớp tên
    assert services.rank_results(cosine, {3}, set(), {1: 1.0, 2: 1.0})[0] == 3


def test_ties_broken_by_id():
    assert services.rank_results({5: 0.2, 3: 0.2, 4: 0.2}, set(), set()) == [3, 4, 5]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("keyword", "expected"),
    [
        ("dac nhan tamm", "Đắc Nhân Tâm"),
        ("harri poter", "Harry Potter"),
        ("nguyn nhat anh", "Nguyễn Nhật Ánh"),
        ("tam ly hok", "Tâm lý học"),
        ("xyzqw", None),
        ("abc", None),
        ("lap trinh python", None),
    ],
)
def test_did_you_mean(keyword, expected):
    BookFactory(title="Đắc Nhân Tâm")
    BookFactory(title="Harry Potter Và Hòn Đá Phù Thủy", authors=[AuthorFactory(name="Ác Quỷ")])
    BookFactory(title="Hành Trình Về Phương Đông")
    BookFactory(
        title="Mắt Biếc",
        authors=[AuthorFactory(name="Nguyễn Nhật Ánh")],
        categories=[CategoryFactory(name="Tâm lý học")],
    )
    assert services.did_you_mean(keyword) == expected


@pytest.mark.django_db
def test_did_you_mean_skips_hidden_books():
    BookFactory(title="Đắc Nhân Tâm", is_active=False)
    assert services.did_you_mean("dac nhan tamm") is None
