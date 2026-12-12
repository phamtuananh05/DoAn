from django.urls import path

from shopping import views

urlpatterns = [
    path("cart", views.CartView.as_view(), name="cart"),
    path("cart/items", views.CartItemsView.as_view(), name="cart-items"),
    path("cart/items/<int:book_id>", views.CartItemDetailView.as_view(), name="cart-item"),
    path("cart/merge", views.CartMergeView.as_view(), name="cart-merge"),
    path("wishlist", views.WishlistView.as_view(), name="wishlist"),
    path("wishlist/<int:book_id>", views.WishlistItemView.as_view(), name="wishlist-item"),
]
