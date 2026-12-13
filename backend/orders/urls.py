from django.urls import path

from orders import views

urlpatterns = [
    path("checkout/summary", views.CheckoutSummaryView.as_view(), name="checkout-summary"),
    path("orders", views.OrdersView.as_view(), name="orders"),
    path("orders/<str:code>", views.OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:code>/cancel", views.OrderCancelView.as_view(), name="order-cancel"),
]
