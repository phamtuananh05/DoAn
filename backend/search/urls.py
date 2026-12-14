from django.urls import path

from search import views

urlpatterns = [
    path("search", views.SearchView.as_view(), name="search"),
    path("search/suggestions", views.SearchSuggestionView.as_view(), name="search-suggestions"),
]
