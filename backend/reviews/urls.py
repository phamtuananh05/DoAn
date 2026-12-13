from django.urls import path

from reviews import views

urlpatterns = [
    path("reviews/<int:pk>", views.ReviewDetailView.as_view(), name="review-detail"),
]
