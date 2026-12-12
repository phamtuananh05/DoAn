import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from accounts.factories import DEFAULT_PASSWORD, UserFactory, UserPreferredCategoryFactory
from accounts.models import User, UserPreferredCategory
from catalog.factories import CategoryFactory

pytestmark = pytest.mark.django_db


def test_auth_user_model_is_accounts_user():
    assert settings.AUTH_USER_MODEL == "accounts.User"
    assert get_user_model() is User
    assert User._meta.db_table == "users"
    assert "rest_framework_simplejwt.token_blacklist" in settings.INSTALLED_APPS


def test_create_user_normalizes_email_and_hashes_password():
    user = User.objects.create_user(
        email="  Khach.Hang@Example.COM ", password="MatKhau@123", full_name="Khách"
    )
    assert user.email == "khach.hang@example.com"
    assert user.password != "MatKhau@123"
    assert user.check_password("MatKhau@123")


def test_user_defaults():
    user = UserFactory()
    assert user.role == User.Role.CUSTOMER
    assert user.is_active is True
    assert user.is_simulated is False
    assert user.date_joined is not None
    assert user.is_admin is False
    assert user.check_password(DEFAULT_PASSWORD)


def test_create_superuser_is_admin_role():
    admin = User.objects.create_superuser(
        email="admin@example.com", password="x", full_name="Quản trị"
    )
    assert admin.role == User.Role.ADMIN
    assert admin.is_admin is True


def test_save_normalizes_email():
    user = UserFactory()
    user.email = "MOI@Example.com"
    user.save()
    user.refresh_from_db()
    assert user.email == "moi@example.com"


def test_get_by_natural_key_ignores_case():
    user = UserFactory(email="a@example.com")
    assert User.objects.get_by_natural_key("A@EXAMPLE.com") == user


def test_email_unique():
    UserFactory(email="a@example.com")
    with pytest.raises(IntegrityError):
        UserFactory(email="a@example.com")


def test_email_unique_case_insensitive_via_save():
    UserFactory(email="a@example.com")
    with pytest.raises(IntegrityError):
        UserFactory(email="A@Example.com")


def test_email_unique_case_insensitive_via_bulk_create():
    # bulk_create không gọi save(), ràng buộc UNIQUE(LOWER(email)) ở DB vẫn chặn
    UserFactory(email="a@example.com")
    with pytest.raises(IntegrityError):
        User.objects.bulk_create([User(email="A@EXAMPLE.COM", full_name="Trùng")])


def test_email_unique_case_insensitive_via_update():
    UserFactory(email="a@example.com")
    other = UserFactory(email="b@example.com")
    with pytest.raises(IntegrityError):
        User.objects.filter(pk=other.pk).update(email="A@Example.com")


def test_preferred_category_unique():
    pref = UserPreferredCategoryFactory()
    with pytest.raises(IntegrityError):
        UserPreferredCategory.objects.create(user=pref.user, category=pref.category)


def test_preferred_categories_m2m():
    user = UserFactory()
    categories = CategoryFactory.create_batch(2)
    user.preferred_categories.set(categories)
    assert set(user.preferred_categories.all()) == set(categories)
    assert UserPreferredCategory.objects.filter(user=user).count() == 2
