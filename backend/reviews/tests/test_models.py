import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError

from reviews.factories import ReviewFactory
from reviews.models import Review

pytestmark = pytest.mark.django_db


def test_review_unique_user_book():
    # BR11: mỗi khách hàng chỉ đánh giá một sách một lần
    review = ReviewFactory()
    with pytest.raises(IntegrityError):
        ReviewFactory(user=review.user, book=review.book)


@pytest.mark.parametrize("rating", [0, 6])
def test_rating_out_of_range(rating):
    with pytest.raises(IntegrityError):
        ReviewFactory(rating=rating)


@pytest.mark.parametrize("rating", [1, 5])
def test_rating_in_range(rating):
    assert ReviewFactory(rating=rating).is_visible is True


def test_delete_user_cascades_reviews():
    review = ReviewFactory()
    review.user.delete()
    assert not Review.objects.exists()


def test_delete_reviewed_book_is_protected():
    review = ReviewFactory()
    with pytest.raises(ProtectedError):
        review.book.delete()
