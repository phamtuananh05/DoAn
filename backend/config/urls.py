from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import path


def health(request):
    """Kiểm tra backend còn hoạt động."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("api/health", health),
]

if settings.DEBUG:
    # Phục vụ ảnh bìa ở môi trường phát triển; môi trường chạy thật do Nginx đảm nhận
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
