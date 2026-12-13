"""Đường dẫn quản trị danh mục và sách, gắn dưới /api/admin/ (03-api.md mục 10.1)."""

from django.urls import path

from catalog import admin_views as views

urlpatterns = [
    path("books", views.AdminBookListView.as_view(), name="admin-book-list"),
    path("books/<int:pk>", views.AdminBookDetailView.as_view(), name="admin-book-detail"),
    path("books/<int:pk>/cover", views.AdminBookCoverView.as_view(), name="admin-book-cover"),
    path("categories", views.AdminCategoryListView.as_view(), name="admin-category-list"),
    path(
        "categories/<int:pk>",
        views.AdminCategoryDetailView.as_view(),
        name="admin-category-detail",
    ),
    path("authors", views.AdminAuthorListView.as_view(), name="admin-author-list"),
    path("authors/<int:pk>", views.AdminAuthorDetailView.as_view(), name="admin-author-detail"),
    path("publishers", views.AdminPublisherListView.as_view(), name="admin-publisher-list"),
    path(
        "publishers/<int:pk>",
        views.AdminPublisherDetailView.as_view(),
        name="admin-publisher-detail",
    ),
]
