import pytest

from catalog.factories import BookFactory
from catalog.models import Book
from catalog.utils import make_slug, vietnamese_slugify


def test_vietnamese_slugify_keeps_d():
    assert vietnamese_slugify("Đắc Nhân Tâm") == "dac-nhan-tam"
    assert vietnamese_slugify("Đường Đến Điện Biên") == "duong-den-dien-bien"
    assert vietnamese_slugify("Tôi Thấy Hoa Vàng Trên Cỏ Xanh") == "toi-thay-hoa-vang-tren-co-xanh"


@pytest.mark.django_db
def test_make_slug_adds_suffix_when_taken():
    BookFactory(slug="dac-nhan-tam")
    assert make_slug("Đắc Nhân Tâm", Book, 280) == "dac-nhan-tam-2"
    BookFactory(slug="dac-nhan-tam-2")
    assert make_slug("Đắc Nhân Tâm", Book, 280) == "dac-nhan-tam-3"


@pytest.mark.django_db
def test_make_slug_respects_max_length():
    BookFactory(slug="a" * 10)
    slug = make_slug("a" * 50, Book, 10)
    assert slug == "a" * 8 + "-2"
    assert len(slug) <= 10


@pytest.mark.django_db
def test_make_slug_exclude_self():
    book = BookFactory(slug="dac-nhan-tam")
    assert make_slug("Đắc Nhân Tâm", Book, 280, exclude_pk=book.pk) == "dac-nhan-tam"


@pytest.mark.django_db
def test_make_slug_empty_text():
    assert make_slug("!!!", Book, 280) == "item"
