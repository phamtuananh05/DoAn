from django.urls import path

from recommendations import views

urlpatterns = [
    path("home", views.HomeRecommendationView.as_view(), name="recommendations-home"),
    path("cart", views.CartRecommendationView.as_view(), name="recommendations-cart"),
    path("popular", views.PopularRecommendationView.as_view(), name="recommendations-popular"),
]
