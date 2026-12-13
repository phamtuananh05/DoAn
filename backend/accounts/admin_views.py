"""API quản trị người dùng (03-api.md mục 10.2, UC23). Logic nằm trong accounts/services.py.

Không có API xóa người dùng (BR12): chỉ khóa bằng is_active.
"""

from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import services
from accounts.admin_serializers import (
    AdminUserQuerySerializer,
    AdminUserSerializer,
    UserActiveSerializer,
)
from accounts.permissions import ADMIN_PERMISSIONS


class AdminUserListView(ListAPIView):
    permission_classes = ADMIN_PERMISSIONS
    serializer_class = AdminUserSerializer

    def get_queryset(self):
        params = AdminUserQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.filter_admin_users(params.validated_data)


class AdminUserDetailView(APIView):
    """PATCH {is_active}: khóa hoặc mở khóa."""

    permission_classes = ADMIN_PERMISSIONS

    def patch(self, request, pk):
        serializer = UserActiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.set_user_active(request.user, pk, serializer.validated_data["is_active"])
        return Response(AdminUserSerializer(user).data)
