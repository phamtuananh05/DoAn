"""API tài khoản (03-api.md mục 2). Logic nằm trong accounts/services.py."""

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts import services
from accounts.cookies import clear_refresh_cookie, get_refresh_cookie, set_refresh_cookie
from accounts.permissions import IsCustomer, RequireXRequestedWith
from accounts.serializers import (
    CategoryBriefSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    PreferredCategoriesSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)
from config.exceptions import ApiError


class PublicAuthView(APIView):
    """Không đọc header Authorization: access token hết hạn không làm hỏng request."""

    authentication_classes = []
    permission_classes = [AllowAny]


class RegisterView(PublicAuthView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.register_user(
            email=data["email"],
            password=data["password"],
            full_name=data["full_name"],
            category_ids=data.get("preferred_category_ids"),
        )
        # Chỉ tạo tài khoản, không cấp token: frontend tự gọi login ngay sau đó
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(PublicAuthView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, refresh = services.login(**serializer.validated_data)
        response = Response(
            {"access": str(refresh.access_token), "user": UserSerializer(user).data}
        )
        # Refresh token chỉ nằm trong cookie httpOnly, không trả trong body
        set_refresh_cookie(response, str(refresh))
        return response


class RefreshCookieView(PublicAuthView):
    """Cơ sở cho refresh, logout: bắt buộc header X-Requested-With (chống CSRF)."""

    permission_classes = [AllowAny, RequireXRequestedWith]

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        # Lỗi token (hỏng, hết hạn, bị khóa...) thì xóa cookie để trình duyệt không giữ
        # cookie hỏng. Riêng thiếu header thì KHÔNG xóa: request có thể do trang web lạ gửi,
        # không được để trang đó làm người dùng bị đăng xuất.
        if not (isinstance(exc, ApiError) and exc.error_code == "CSRF_HEADER_MISSING"):
            clear_refresh_cookie(response)
        return response


class RefreshView(RefreshCookieView):
    def post(self, request):
        refresh = services.rotate_refresh_token(get_refresh_cookie(request))
        response = Response({"access": str(refresh.access_token)})
        set_refresh_cookie(response, str(refresh))
        return response


class LogoutView(RefreshCookieView):
    def post(self, request):
        services.logout(get_refresh_cookie(request))
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh = services.change_password(request.user, **serializer.validated_data)
        response = Response({"access": str(refresh.access_token)})
        set_refresh_cookie(response, str(refresh))
        return response


class PreferredCategoriesView(APIView):
    # Thể loại quan tâm chỉ dành cho khách hàng (👤)
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        categories = request.user.preferred_categories.order_by("name")
        return Response(CategoryBriefSerializer(categories, many=True).data)

    def put(self, request):
        serializer = PreferredCategoriesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_preferred_categories(request.user, serializer.validated_data["category_ids"])
        return self.get(request)
