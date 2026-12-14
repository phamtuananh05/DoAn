import random
import time
from datetime import timedelta

import numpy as np
import pytest
from django.core.cache import cache
from django.utils import timezone

from accounts.factories import UserFactory, UserPreferredCategoryFactory
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Author, Book, BookAuthor, BookCategory, Category
from interactions.factories import UserInteractionFactory
from recommendations import artifacts, content_based
from recommendations.content_based import (
    TrainingError,
    book_document,
    build_tfidf_model,
    content_queryset,
    get_tfidf_model,
    search_similarity,
    similar_book_ids,
    train_tfidf,
    user_cb_scores,
)
from recommendations.models import ModelTrainingRun
from recommendations.services import similar_cb_cache_key

pytestmark = pytest.mark.django_db


def scores_for(book, model):
    return dict(similar_book_ids(book.id, model, full=True))


def doc(book, **kwargs):
    return book_document(content_queryset().get(pk=book.id), **kwargs)


# ===== Văn bản của sách =====


def test_document_repeats_fields_by_weight(corpus):
    book = corpus.books["literature"][0]
    segments = doc(book).split("\n")
    title = "tựa 0 mưa"
    author = "hoàng minh khôi"
    assert segments.count(title) == 2
    assert segments.count(author) == 3
    assert segments.count("văn học") == 3
    assert segments.count("nhà xuất bản trẻ") == 1
    assert len(segments) == 2 + 3 + 3 + 1 + 1


def test_document_weights_from_settings(corpus, settings):
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "CB_FIELD_WEIGHTS": {
            "title": 1,
            "authors": 5,
            "categories": 1,
            "publisher": 0,
            "description": 1,
        },
    }
    segments = doc(corpus.books["literature"][0]).split("\n")
    assert segments.count("hoàng minh khôi") == 5
    assert "nhà xuất bản trẻ" not in segments


def test_stopwords_removed_only_from_description(db):
    book = BookFactory(
        title="Không Đến Một",
        description="Đây là câu chuyện không có hồi kết của những người trẻ.",
        authors=[AuthorFactory(name="Trần Văn Một")],
    )
    segments = doc(book).split("\n")
    assert segments[0] == "không đến một"
    description = segments[-1]
    assert "không" not in description.split()
    assert description == "câu chuyện hồi kết người trẻ"
    # Bộ tìm kiếm: cũng giữ nguyên tên sách
    assert doc(book, accentless=True).split("\n")[0] == "khong den mot"


def test_title_stopwords_kept_in_vectors(db):
    target = BookFactory(title="Không Đến Một", description="Truyện ngắn về tuổi trẻ đô thị.")
    for i in range(4):
        BookFactory(title=f"Sách khác {i}", description=f"Kinh tế học căn bản phần {i}.")
    model = build_tfidf_model()

    vocabulary = model.cb_vectorizer.vocabulary_
    assert "không" in vocabulary and "không đến" in vocabulary
    assert "khong den" in model.search_vectorizer.vocabulary_
    top_id, _ = search_similarity("khong den mot", model)[0]
    assert top_id == target.id


def test_no_bigram_across_fields(corpus):
    model = build_tfidf_model()
    # Cuối tên sách "mưa" + đầu tên tác giả "hoàng" không được thành bigram
    assert "mưa hoàng" not in model.cb_vectorizer.vocabulary_
    # Cuối và đầu của hai lần lặp tên sách cũng vậy
    assert "mưa tựa" not in model.cb_vectorizer.vocabulary_


# ===== Sách tương tự =====


def test_same_author_then_same_category_rank_higher(corpus):
    """Tiêu chí B14: cùng tác giả > cùng thể loại > khác thể loại."""
    model = build_tfidf_model()
    for theme in ("literature", "economics", "science"):
        book, same_author, same_category, _ = corpus.books[theme]
        other = [b for t, items in corpus.books.items() if t != theme for b in items]
        scores = scores_for(book, model)
        assert scores[same_author.id] > scores[same_category.id]
        assert scores[same_category.id] > max(scores.get(b.id, 0.0) for b in other)


def test_stored_top_excludes_itself_and_is_sorted(corpus):
    model = build_tfidf_model()
    for row, book_id in enumerate(model.book_ids):
        assert book_id not in model.similar_ids[row]
        scores = model.similar_scores[row]
        assert np.all(scores[:-1] >= scores[1:])
    assert model.similar_ids.shape == (12, 11)


def test_stored_count_from_settings(corpus, settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SIMILAR_BOOKS_STORED": 4}
    model = build_tfidf_model()
    assert model.similar_ids.shape == (12, 4)
    assert len(similar_book_ids(corpus.books["science"][0].id, model)) <= 4


def test_hidden_books_not_in_model(corpus):
    hidden = corpus.books["literature"][1]
    hidden.is_active = False
    hidden.save()
    model = build_tfidf_model()
    assert hidden.id not in model
    assert hidden.id not in model.similar_ids
    book = corpus.books["literature"][0]
    assert hidden.id not in scores_for(book, model)


def test_deterministic_with_ties_by_id(db):
    # Các sách giống hệt nhau về nội dung: điểm bằng nhau, xếp theo id tăng dần
    category = CategoryFactory(name="Thơ")
    publisher = PublisherFactory(name="Hội Nhà Văn")
    books = [
        BookFactory(
            title="Bản sao",
            description="Một tập thơ về mùa thu",
            categories=[category],
            publisher=publisher,
        )
        for _ in range(4)
    ]
    BookFactory(title="Khác hẳn", description="Sách nấu ăn món chay")
    first = build_tfidf_model()
    second = build_tfidf_model()
    assert np.array_equal(first.similar_ids, second.similar_ids)
    ranked = [book_id for book_id, _ in similar_book_ids(books[0].id, first)]
    assert ranked[:3] == [b.id for b in books[1:]]


def test_new_book_after_training_still_has_similar(corpus):
    model = build_tfidf_model()
    newcomer = BookFactory(
        title="Tựa mới",
        description=corpus.books["science"][0].description,
        authors=[corpus.authors["science"][0]],
        categories=[corpus.categories["science"]],
    )
    assert newcomer.id not in model
    ranked = similar_book_ids(newcomer.id, model)
    science_ids = {b.id for b in corpus.books["science"]}
    assert {book_id for book_id, _ in ranked[:4]} == science_ids
    assert newcomer.id not in {book_id for book_id, _ in ranked}


def test_missing_book_returns_empty(corpus):
    model = build_tfidf_model()
    assert similar_book_ids(999_999, model) == []


def test_search_vectors_without_accents(db):
    target = BookFactory(title="Đắc Nhân Tâm", description="Nghệ thuật giao tiếp, ứng xử.")
    BookFactory(title="Nhà Giả Kim", description="Hành trình theo đuổi ước mơ.")
    BookFactory(title="Tâm Lý Học Đám Đông", description="Hành vi của đám đông.")
    model = build_tfidf_model()

    results = search_similarity("dac nhan tam", model)
    assert results[0][0] == target.id
    # Gõ có dấu cũng như không dấu
    assert search_similarity("Đắc Nhân Tâm", model)[0][0] == target.id
    assert search_similarity("   ", model) == []
    # Bộ CB vẫn giữ dấu
    assert "tâm" in model.cb_vectorizer.vocabulary_
    assert "tam" not in model.cb_vectorizer.vocabulary_


# ===== Huấn luyện, lưu, nạp =====


def test_train_records_success_run(corpus, _artifacts_dir):
    run = train_tfidf()
    run.refresh_from_db()
    assert run.model_type == "tfidf"
    assert run.status == "success"
    assert run.trigger == "manual"
    assert run.num_books == 12
    assert run.finished_at is not None
    assert set(run.metrics) == {"vocab_size", "search_vocab_size", "build_seconds"}
    assert run.artifact_path.startswith("tfidf/") and run.artifact_path.endswith(".joblib")
    assert (_artifacts_dir / run.artifact_path).is_file()
    # Không để lại file tạm
    assert not list((_artifacts_dir / "tfidf").glob(".*.tmp"))


def test_train_stores_trigger_and_admin(corpus):
    admin = UserFactory(role="admin")
    run = train_tfidf(trigger=ModelTrainingRun.Trigger.DATA_CHANGE, triggered_by=admin)
    assert (run.trigger, run.triggered_by_id) == ("data_change", admin.id)


def test_get_model_none_until_trained_and_never_trains(corpus):
    assert get_tfidf_model() is None
    assert not ModelTrainingRun.objects.exists()
    train_tfidf()
    model = get_tfidf_model()
    assert model is not None
    assert len(model.book_ids) == 12
    assert model.artifact_path == ModelTrainingRun.objects.get().artifact_path


def test_loaded_model_is_reused_and_reloaded_when_path_changes(corpus, monkeypatch):
    train_tfidf()
    calls = []
    original = artifacts.joblib.load
    monkeypatch.setattr(artifacts.joblib, "load", lambda path: calls.append(path) or original(path))
    first = get_tfidf_model()
    assert get_tfidf_model() is first
    assert len(calls) == 1

    # Tiến trình khác vừa huấn luyện lại: đường dẫn đổi thì nạp lại
    BookFactory(title="Sách thêm", description="Nội dung hoàn toàn mới về hội họa.")
    train_tfidf()
    second = get_tfidf_model()
    assert second is not first
    assert len(second.book_ids) == 13
    assert len(calls) == 2


def test_failed_training_keeps_old_model(corpus, monkeypatch):
    train_tfidf()
    old = get_tfidf_model()

    def broken(model):
        raise OSError("Ổ đĩa đầy")

    monkeypatch.setattr(content_based, "save_model", broken)
    with pytest.raises(OSError):
        train_tfidf()

    failed = ModelTrainingRun.objects.latest("id")
    assert failed.status == "failed"
    assert failed.error_message == "Ổ đĩa đầy"
    assert failed.finished_at is not None
    assert failed.artifact_path == ""
    assert get_tfidf_model() is old


def test_too_few_books_fails(db):
    BookFactory()
    with pytest.raises(TrainingError):
        train_tfidf()
    run = ModelTrainingRun.objects.get()
    assert run.status == "failed"
    assert "ít nhất 2 sách" in run.error_message


def test_missing_artifact_file_returns_none(corpus, _artifacts_dir):
    run = train_tfidf()
    (_artifacts_dir / run.artifact_path).unlink()
    assert get_tfidf_model() is None


def test_artifact_path_outside_dir_is_rejected(corpus, tmp_path):
    ModelTrainingRun.objects.create(
        model_type="tfidf",
        status="success",
        trigger="manual",
        artifact_path="../../etc/passwd",
        finished_at=timezone.now(),
    )
    assert get_tfidf_model() is None


def test_training_clears_similar_cache_after_commit(corpus, django_capture_on_commit_callbacks):
    books = [b for items in corpus.books.values() for b in items]
    hidden = books[0]
    hidden.is_active = False
    hidden.save()
    for book in books:
        cache.set(similar_cb_cache_key(book.id), {"model": "cu", "ids": [1]})

    with django_capture_on_commit_callbacks(execute=True):
        train_tfidf()
        assert cache.get(similar_cb_cache_key(books[1].id)) is not None
    # Xóa cả khóa của sách bị ẩn
    assert all(cache.get(similar_cb_cache_key(b.id)) is None for b in books)


def test_build_time_with_161_books(db):
    """Đo thời gian xây mô hình với số sách bằng dữ liệu thật (161 cuốn, mô tả ~80 từ)."""
    rng = random.Random(42)
    vocabulary = [
        f"{a}{b}"
        for a in ("b", "c", "d", "gi", "h", "kh", "l", "m", "ng", "nh", "ph", "th", "tr", "v")
        for b in ("a", "ăn", "âm", "e", "ê", "i", "o", "ô", "ơn", "u", "ư", "ương")
    ]
    publisher = PublisherFactory()
    categories = [Category.objects.create(name=f"Thể loại {i}", slug=f"tl-{i}") for i in range(10)]
    authors = [Author.objects.create(name=f"Tác giả {i}") for i in range(90)]
    books = Book.objects.bulk_create(
        Book(
            title=" ".join(rng.choices(vocabulary, k=4)),
            slug=f"sach-do-thoi-gian-{i}",
            description=" ".join(rng.choices(vocabulary, k=80)),
            price=100000,
            stock=5,
            publisher=publisher,
        )
        for i in range(161)
    )
    BookAuthor.objects.bulk_create(
        BookAuthor(book=b, author=authors[i % len(authors)], position=0)
        for i, b in enumerate(books)
    )
    BookCategory.objects.bulk_create(
        BookCategory(book=b, category=categories[i % len(categories)]) for i, b in enumerate(books)
    )

    started = time.perf_counter()
    run = train_tfidf()
    elapsed = time.perf_counter() - started
    assert run.num_books == 161
    assert elapsed < 10


# ===== Hồ sơ người dùng =====


def interact(user, book, kind, value=None, days_ago=0):
    return UserInteractionFactory(
        user=user,
        book=book,
        type=kind,
        value=value,
        created_at=timezone.now() - timedelta(days=days_ago),
    )


def test_user_scores_favour_interacted_category(corpus):
    model = build_tfidf_model()
    user = UserFactory()
    interact(user, corpus.books["economics"][0], "purchase")
    interact(user, corpus.books["economics"][2], "wishlist")

    scores = user_cb_scores(user, model)
    assert len(scores) == 12
    economics = [scores[b.id] for b in corpus.books["economics"]]
    others = [scores[b.id] for t in ("literature", "science") for b in corpus.books[t]]
    assert min(economics) > max(others)


def test_preferred_categories_added_to_profile(corpus):
    model = build_tfidf_model()
    user = UserFactory()
    UserPreferredCategoryFactory(user=user, category=corpus.categories["science"])

    scores = user_cb_scores(user, model)
    science = [scores[b.id] for b in corpus.books["science"]]
    others = [scores[b.id] for t in ("literature", "economics") for b in corpus.books[t]]
    assert min(science) > max(others)


def test_category_weight_from_settings(corpus, settings):
    model = build_tfidf_model()
    user = UserFactory()
    interact(user, corpus.books["economics"][0], "view")
    UserPreferredCategoryFactory(user=user, category=corpus.categories["science"])
    science_book = corpus.books["science"][1]

    low = user_cb_scores(user, model)[science_book.id]
    settings.RECOMMENDER = {**settings.RECOMMENDER, "CB_PREFERRED_CATEGORY_WEIGHT": 30}
    high = user_cb_scores(user, model)[science_book.id]
    assert high > low


def test_low_rated_books_excluded_from_profile(corpus, settings):
    model = build_tfidf_model()
    user = UserFactory()
    disliked = corpus.books["literature"][0]
    interact(user, disliked, "purchase", days_ago=3)
    interact(user, disliked, "rating", value=2, days_ago=1)
    interact(user, corpus.books["science"][0], "view")

    scores = user_cb_scores(user, model)
    literature = [scores[b.id] for b in corpus.books["literature"][1:]]
    science = [scores[b.id] for b in corpus.books["science"][1:]]
    # Sách bị chê không kéo hồ sơ về thể loại văn học
    assert max(literature) < min(science)

    # Hạ ngưỡng thì đánh giá 2 sao lại được tính
    settings.RECOMMENDER = {**settings.RECOMMENDER, "CB_PROFILE_MIN_RATING": 2}
    lowered = user_cb_scores(user, model)
    book = corpus.books["literature"][1]
    assert lowered[book.id] > scores[book.id]


def test_only_disliked_books_gives_empty_profile(corpus):
    model = build_tfidf_model()
    user = UserFactory()
    interact(user, corpus.books["literature"][0], "rating", value=1)
    assert user_cb_scores(user, model) == {}


def test_only_recent_books_in_profile(corpus, settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "CB_PROFILE_RECENT_BOOKS": 2}
    model = build_tfidf_model()
    user = UserFactory()
    # Tương tác cũ với sách khoa học, gần đây với 2 sách kinh tế
    for i, book in enumerate(corpus.books["science"]):
        interact(user, book, "purchase", days_ago=30 + i)
    interact(user, corpus.books["economics"][0], "view", days_ago=1)
    interact(user, corpus.books["economics"][2], "view", days_ago=2)

    scores = user_cb_scores(user, model)
    economics = corpus.books["economics"][1]
    assert scores[economics.id] > max(scores[b.id] for b in corpus.books["science"])


def test_hidden_interacted_books_ignored(corpus):
    hidden = corpus.books["literature"][0]
    hidden.is_active = False
    hidden.save()
    model = build_tfidf_model()
    user = UserFactory()
    interact(user, hidden, "purchase")
    assert user_cb_scores(user, model) == {}


def test_empty_profile_returns_empty(corpus):
    model = build_tfidf_model()
    assert user_cb_scores(UserFactory(), model) == {}


def test_candidate_ids_limit_output(corpus):
    model = build_tfidf_model()
    user = UserFactory()
    interact(user, corpus.books["science"][0], "view")
    wanted = [corpus.books["science"][1].id, corpus.books["economics"][0].id, 999_999]
    assert set(user_cb_scores(user, model, candidate_ids=wanted)) == set(wanted[:2])
