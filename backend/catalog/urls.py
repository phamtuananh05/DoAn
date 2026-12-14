from django.urls import path

from catalog import views

urlpatterns = [
    path("categories", views.CategoryListView.as_view(), name="category-list"),
    path("authors", views.AuthorListView.as_view(), name="author-list"),
    path("publishers", views.PublisherListView.as_view(), name="publisher-list"),
    path("books", views.BookListView.as_view(), name="book-list"),
    path("books/<slug:slug>", views.BookDetailView.as_view(), name="book-detail"),
    path("books/<slug:slug>/similar", views.BookSimilarView.as_view(), name="book-similar"),
    path("books/<slug:slug>/also-liked", views.BookAlsoLikedView.as_view(), name="book-also-liked"),
    path("books/<slug:slug>/reviews", views.BookReviewListView.as_view(), name="book-reviews"),
]
