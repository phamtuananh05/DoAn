"""Người dùng và thể loại quan tâm (02-database.md mục 3.1)."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


def normalize_email(email):
    """Email lưu dạng chữ thường, bỏ khoảng trắng đầu cuối (BR01)."""
    return (email or "").strip().lower()


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        email = normalize_email(email)
        if not email:
            raise ValueError("Email là bắt buộc.")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        # Không dùng is_staff/is_superuser; quản trị viên xác định bằng role
        extra_fields["role"] = User.Role.ADMIN
        return self.create_user(email, password, **extra_fields)

    def get_by_natural_key(self, username):
        return self.get(email=normalize_email(username))


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Khách hàng"
        ADMIN = "admin", "Quản trị viên"

    email = models.EmailField(max_length=255, unique=True)
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15, blank=True)
    address = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    is_active = models.BooleanField(default=True)
    # Người dùng giả do generate_simulated_data tạo (04-goi-y.md mục 10)
    is_simulated = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    preferred_categories = models.ManyToManyField(
        "catalog.Category",
        through="UserPreferredCategory",
        related_name="preferred_by",
        blank=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        constraints = [
            # Chặn email trùng khác hoa thường kể cả khi ghi bằng bulk_create/update
            models.UniqueConstraint(Lower("email"), name="users_email_lower_uniq"),
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = normalize_email(self.email)
        super().save(*args, **kwargs)

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN


class UserPreferredCategory(models.Model):
    """Thể loại quan tâm của khách hàng (UC01, UC11)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    category = models.ForeignKey("catalog.Category", on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "user_preferred_categories"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "category"], name="uniq_user_preferred_category"
            ),
        ]

    def __str__(self):
        return f"{self.user_id} - {self.category_id}"
