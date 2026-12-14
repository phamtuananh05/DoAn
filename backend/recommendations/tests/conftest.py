from types import SimpleNamespace

import pytest

from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory

# Từ vựng riêng của từng thể loại, để sách cùng thể loại có nội dung chung
THEMES = {
    "literature": (
        "Câu chuyện tình yêu tuổi thơ nơi làng quê, nhân vật chính mang nhiều ký ức "
        "và cảm xúc về gia đình, bạn bè, mùa hè rực rỡ"
    ),
    "economics": (
        "Phân tích doanh nghiệp, thị trường tài chính, đầu tư chứng khoán, lợi nhuận "
        "và chiến lược quản trị trong nền kinh tế toàn cầu"
    ),
    "science": (
        "Khám phá vũ trụ, vật lý lượng tử, thuyết tiến hóa sinh học, nguyên tử "
        "và các thí nghiệm thiên văn học hiện đại"
    ),
}
# Từ riêng của từng cuốn, để các sách cùng thể loại không giống hệt nhau
EXTRA_WORDS = ["mưa", "biển", "núi", "rừng", "sông", "gió"]
# Tên tác giả không có âm tiết chung với nhau
AUTHOR_NAMES = [
    "Hoàng Minh Khôi",
    "Lê Thu Trang",
    "Phạm Quốc Bảo",
    "Đỗ Hải Yến",
    "Vũ Đức Thắng",
    "Bùi Ngọc Lan",
]


@pytest.fixture
def corpus(db):
    """12 sách, 3 thể loại; mỗi thể loại 4 sách của 2 tác giả (2 sách mỗi tác giả).

    Trả SimpleNamespace: books[theme][i], categories[theme], authors[theme][j].
    """
    publishers = [PublisherFactory(name="Nhà xuất bản Trẻ"), PublisherFactory(name="Kim Đồng")]
    names = {"literature": "Văn học", "economics": "Kinh tế", "science": "Khoa học"}
    categories = {key: CategoryFactory(name=name) for key, name in names.items()}
    authors, books = {}, {}
    counter = 0
    author_names = list(AUTHOR_NAMES)
    for theme, base in THEMES.items():
        authors[theme] = [AuthorFactory(name=author_names.pop(0)) for _ in range(2)]
        books[theme] = []
        for i in range(4):
            author = authors[theme][i // 2]
            extra = EXTRA_WORDS[counter % len(EXTRA_WORDS)]
            book = BookFactory(
                title=f"Tựa {counter} {extra}",
                description=f"{base}. Hình ảnh {extra} xuất hiện xuyên suốt câu chuyện.",
                publisher=publishers[counter % 2],
                authors=[author],
                categories=[categories[theme]],
            )
            books[theme].append(book)
            counter += 1
    return SimpleNamespace(books=books, categories=categories, authors=authors)
