"""Đường dẫn thống kê, gắn dưới /api/admin/stats/ (03-api.md mục 10.4)."""

from django.urls import path

from stats import views

urlpatterns = [
    path("overview", views.OverviewView.as_view(), name="stats-overview"),
    path("revenue", views.RevenueView.as_view(), name="stats-revenue"),
    path("top-books", views.TopBooksView.as_view(), name="stats-top-books"),
    path("orders-by-status", views.OrdersByStatusView.as_view(), name="stats-orders-by-status"),
]
