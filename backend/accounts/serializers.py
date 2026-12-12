from rest_framework import serializers

from accounts.models import User, normalize_email
from accounts.validators import validate_password_rule, validate_person_name, validate_phone
from catalog.models import Category


class CategoryIdsField(serializers.ListField):
    """Danh sách id thể loại: loại trùng (giữ thứ tự), mọi id phải tồn tại."""

    child = serializers.IntegerField(min_value=1)

    def to_internal_value(self, data):
        ids = list(dict.fromkeys(super().to_internal_value(data)))
        existing = set(Category.objects.filter(id__in=ids).values_list("id", flat=True))
        missing = [cid for cid in ids if cid not in existing]
        if missing:
            raise serializers.ValidationError(
                "Thể loại không tồn tại: " + ", ".join(str(cid) for cid in missing) + "."
            )
        return ids


class NormalizedEmailField(serializers.EmailField):
    """Email đúng định dạng, chuẩn hóa về chữ thường (03-api.md mục 1.7)."""

    def to_internal_value(self, data):
        return normalize_email(super().to_internal_value(data))


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "address", "role", "date_joined"]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = NormalizedEmailField(max_length=255)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    full_name = serializers.CharField(trim_whitespace=False)
    preferred_category_ids = CategoryIdsField(required=False, allow_empty=True)

    def validate_password(self, value):
        return validate_password_rule(value)

    def validate_full_name(self, value):
        return validate_person_name(value)


class LoginSerializer(serializers.Serializer):
    email = NormalizedEmailField()
    password = serializers.CharField(trim_whitespace=False)


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """PATCH /api/me: chỉ sửa họ tên, số điện thoại, địa chỉ mặc định."""

    full_name = serializers.CharField(trim_whitespace=False)
    # Cho phép chuỗi rỗng để xóa số điện thoại; có giá trị thì phải đúng quy tắc
    phone = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True, max_length=255)

    class Meta:
        model = User
        fields = ["full_name", "phone", "address"]

    def validate_full_name(self, value):
        return validate_person_name(value)

    def validate_phone(self, value):
        return validate_phone(value) if value.strip() else ""


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)

    def validate_new_password(self, value):
        return validate_password_rule(value)


class CategoryBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class PreferredCategoriesSerializer(serializers.Serializer):
    category_ids = CategoryIdsField(allow_empty=True)
