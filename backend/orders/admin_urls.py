"""Đường dẫn quản trị đơn hàng, gắn dưới /api/admin/ (03-api.md mục 10.2)."""

from django.urls import path

from orders import admin_views as views

urlpatterns = [
    path("orders", views.AdminOrderListView.as_view(), name="admin-order-list"),
    path("orders/<str:code>", views.AdminOrderDetailView.as_view(), name="admin-order-detail"),
    path(
        "orders/<str:code>/status",
        views.AdminOrderStatusView.as_view(),
        name="admin-order-status",
    ),
]
