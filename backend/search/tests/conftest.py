from types import SimpleNamespace

import pytest

from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from recommendations.content_based import train_tfidf


@pytest.fixture
def shelf(db):
    """Kho sách nhỏ gần với dữ liệu thật, đã huấn luyện TF-IDF.

    Trả SimpleNamespace: books[khóa], authors[khóa], categories[khóa].
    """
    publisher = PublisherFactory(name="Nhà xuất bản Tổng hợp")
    categories = {
        "skills": CategoryFactory(name="Kỹ năng sống", slug="ky-nang-song"),
        "psychology": CategoryFactory(name="Tâm lý học", slug="tam-ly-hoc"),
        "novel": CategoryFactory(name="Tiểu thuyết", slug="tieu-thuyet"),
        "vn": CategoryFactory(name="Văn học Việt Nam", slug="van-hoc-viet-nam"),
        "history": CategoryFactory(name="Lịch sử", slug="lich-su"),
    }
    authors = {
        "carnegie": AuthorFactory(name="Dale Carnegie"),
        "coelho": AuthorFactory(name="Paulo Coelho"),
        "nna": AuthorFactory(name="Nguyễn Nhật Ánh"),
        "lebon": AuthorFactory(name="Gustave Le Bon"),
        "ariely": AuthorFactory(name="Dan Ariely"),
        "rowling": AuthorFactory(name="J. K. Rowling"),
        "historian": AuthorFactory(name="Trần Trọng Kim"),
    }
    specs = {
        "dac_nhan_tam": (
            "Đắc Nhân Tâm",
            "carnegie",
            "skills",
            900,
            "Nghệ thuật giao tiếp, ứng xử và thuyết phục người khác trong công việc.",
        ),
        "nha_gia_kim": (
            "Nhà Giả Kim",
            "coelho",
            "novel",
            700,
            "Chàng chăn cừu Santiago lên đường theo đuổi giấc mơ và kho báu ở sa mạc.",
        ),
        "mat_biec": (
            "Mắt Biếc",
            "nna",
            "vn",
            800,
            "Mối tình đơn phương của Ngạn dành cho Hà Lan ở làng Đo Đo.",
        ),
        "ve_tuoi_tho": (
            "Cho Tôi Xin Một Vé Đi Tuổi Thơ",
            "nna",
            "vn",
            600,
            "Những trò nghịch ngợm hồn nhiên của bọn trẻ con trong xóm nhỏ.",
        ),
        "dam_dong": (
            "Tâm Lý Học Đám Đông",
            "lebon",
            "psychology",
            300,
            "Phân tích hành vi tập thể, cảm xúc và niềm tin của quần chúng.",
        ),
        "phi_ly_tri": (
            "Phi Lý Trí",
            "ariely",
            "psychology",
            200,
            "Những thí nghiệm cho thấy con người ra quyết định thiếu hợp lý.",
        ),
        "harry_potter": (
            "Harry Potter Và Hòn Đá Phù Thủy",
            "rowling",
            "novel",
            500,
            "Cậu bé phù thủy nhập học trường Hogwarts và khám phá phép thuật.",
        ),
        "su_luoc": (
            "Việt Nam Sử Lược",
            "historian",
            "history",
            100,
            "Lịch sử các triều đại phong kiến từ thời dựng nước đến cận đại.",
        ),
    }
    books = {}
    for key, (title, author, category, sold, description) in specs.items():
        books[key] = BookFactory(
            title=title,
            description=description,
            publisher=publisher,
            authors=[authors[author]],
            categories=[categories[category]],
            sold_count=sold,
        )
    train_tfidf()
    return SimpleNamespace(books=books, authors=authors, categories=categories)
