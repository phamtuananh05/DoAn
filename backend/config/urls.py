from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path
from rest_framework.routers import SimpleRouter


def health(request):
    """Kiểm tra backend còn hoạt động."""
    return JsonResponse({"status": "ok"})


# Đường dẫn API không có "/" ở cuối, khớp APPEND_SLASH = False
router = SimpleRouter(trailing_slash=False)

urlpatterns = [
    path("api/health", health),
    path("api/", include("accounts.urls")),
    path("api/", include("catalog.urls")),
    path("api/", include("shopping.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("reviews.urls")),
    path("api/", include("search.urls")),
    path("api/recommendations/", include("recommendations.urls")),
    path("api/admin/", include("catalog.admin_urls")),
    path("api/admin/", include("orders.admin_urls")),
    path("api/admin/", include("accounts.admin_urls")),
    path("api/admin/", include("reviews.admin_urls")),
    path("api/admin/stats/", include("stats.urls")),
    path("api/admin/recommender/", include("recommendations.admin_urls")),
    path("api/", include(router.urls)),
]

if settings.DEBUG:
    # Phục vụ ảnh bìa ở môi trường phát triển; môi trường chạy thật do Nginx đảm nhận
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Lỗi ngoài DRF cũng trả JSON theo định dạng chung (03-api.md mục 1.5)
handler404 = "config.exceptions.json_page_not_found"
handler500 = "config.exceptions.json_server_error"
