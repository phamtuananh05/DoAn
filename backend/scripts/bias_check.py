"""Kiểm tra thiên lệch thời gian của dữ liệu mô phỏng (B21b). Chỉ đọc DB.

Chạy từ thư mục gốc repo:
    docker compose exec -T backend python manage.py shell < backend/scripts/bias_check.py

Nhóm sở thích không lưu trong DB nên script chạy lại chuỗi số ngẫu nhiên của
`generate_simulated_data` (seed mặc định, số người mặc định) bằng chính `simulation._plan_user`
để biết mức của từng cặp (sách nhóm / thể loại yêu thích / sách khác). Số lần gọi bộ sinh số
không phụ thuộc `now`, nên tập sách và mức tái lập được dù chạy ở thời điểm khác lúc sinh.
Sau đó đối chiếu với mốc chia `T` của `evaluate_recommender` (04-goi-y.md mục 11.1).
"""

import random
import statistics
from collections import Counter, defaultdict

from django.db.models import Min
from django.utils import timezone

from accounts.models import User, UserPreferredCategory
from interactions.models import UserInteraction
from recommendations import evaluation as ev
from recommendations import simulation as sim

LEVELS = (
    (sim.RATING_GROUP, "nhom"),
    (sim.RATING_PREFERRED, "the_loai"),
    (sim.RATING_OTHER, "khac"),
)
LEVEL_NAME = dict(LEVELS)
SIM = {"user__is_simulated": True}

# ===== Tái lập mức của từng cặp =====
books, books_by_category = sim._load_books()
book_by_id = {b.id: b for b in books}
rng = random.Random(sim.DEFAULT_SEED)
now = timezone.now()
horizon = now - sim.SAFETY_MARGIN
weights = sim._popularity_weights(rng, list(book_by_id))
group_books = sim._build_taste_groups(rng, books)
fake_users = sim._make_users(rng, sim.DEFAULT_USER_COUNT, "!", now)
db_users = list(User.objects.filter(is_simulated=True).order_by("id"))
assert [u.email for u in db_users] == [u.email for u in fake_users], "Khác số người dùng giả"

db_pairs = defaultdict(set)
for u, b in UserInteraction.objects.filter(**SIM).values_list("user_id", "book_id").distinct():
    db_pairs[u].add(b)
db_prefs = defaultdict(list)
for u, c in (
    UserPreferredCategory.objects.filter(**SIM)
    .order_by("category_id")
    .values_list("user_id", "category_id")
):
    db_prefs[u].append(c)

level_of = {}  # (user_id, book_id) -> tên mức
mismatch_books = mismatch_prefs = 0
for fake, user in zip(fake_users, db_users, strict=True):
    plan = sim._plan_user(
        rng,
        fake.date_joined,
        horizon,
        book_by_id=book_by_id,
        books_by_category=books_by_category,
        group_books=group_books,
        weights=weights,
    )
    for pair in plan.pairs:
        level_of[(user.id, pair.book.id)] = LEVEL_NAME[pair.rating_range]
    mismatch_books += {p.book.id for p in plan.pairs} != db_pairs[user.id]
    mismatch_prefs += plan.preferred_categories != db_prefs[user.id]

print("Tai lap: nguoi lech tap sach", mismatch_books, "| lech the loai", mismatch_prefs)
# Người lệch (nếu có) đã thao tác trên website bằng tài khoản giả: bỏ các cặp không tái lập được
level_of = {p: lv for p, lv in level_of.items() if p[1] in db_pairs[p[0]]}

# ===== Đối chiếu với mốc chia =====
split = ev.split_interactions()
T = split.cutoff
first_view = dict(
    ((u, b), t)
    for u, b, t in UserInteraction.objects.filter(**SIM, type="view")
    .values("user_id", "book_id")
    .annotate(t=Min("created_at"))
    .values_list("user_id", "book_id", "t")
)
types_of = defaultdict(set)
for u, b, ty in UserInteraction.objects.filter(**SIM).values_list("user_id", "book_id", "type"):
    types_of[(u, b)].add(ty)
names = [name for _, name in LEVELS]

print("Moc T:", T, "| T cach now", round((now - T).total_seconds() / 86400, 1), "ngay")

print("\n1) Ty le cap co luot xem dau sau T, theo muc:")
for name in names:
    pairs = [p for p, lv in level_of.items() if lv == name]
    late = sum(first_view[p] >= T for p in pairs)
    print(f"  {name:9} {late:5}/{len(pairs):5} = {late / len(pairs):.3f}")

print("\n2) Phan bo muc cua cap test moi (tat ca / diem>=3 / diem>=4) so voi toan bo:")
tests = {p: s for p, s in split.test_scores.items() if p in level_of}
test_all = Counter(level_of[p] for p in tests)
test3 = Counter(level_of[p] for p, s in tests.items() if s >= 3)
test4 = Counter(level_of[p] for p, s in tests.items() if s >= 4)
everything = Counter(level_of.values())
n_test, n3, n4, n_all = (sum(c.values()) for c in (test_all, test3, test4, everything))
for name in names:
    print(
        f"  {name:9} test {test_all[name]:5} ({test_all[name] / max(n_test, 1):.3f})"
        f" | >=3 {test3[name]:4} ({test3[name] / max(n3, 1):.3f})"
        f" | >=4 {test4[name]:4} ({test4[name] / max(n4, 1):.3f})"
        f" | toan bo {everything[name]:5} ({everything[name] / n_all:.3f})"
    )

print("\n3) Ty le co mua theo muc, luot xem dau truoc / sau T:")
for name in names:
    parts = []
    for after in (False, True):
        pairs = [p for p, lv in level_of.items() if lv == name and (first_view[p] >= T) == after]
        bought = sum("purchase" in types_of[p] for p in pairs)
        parts.append(f"{bought / max(len(pairs), 1):.3f} ({len(pairs)} cap)")
    print(f"  {name:9} truoc T {parts[0]} | sau T {parts[1]}")

print("\n4) Cap test moi co mua / co danh gia:")
bought_tests = sum("purchase" in types_of[p] for p in tests)
rated_tests = sum("rating" in types_of[p] for p in tests)
print(f"  {len(tests)} cap test moi: {bought_tests} co mua, {rated_tests} co danh gia")

print("\n5) Luot xem dau, so ngay truoc now (trung vi, nho nhat) theo muc va co mua:")
for name in names:
    for bought in (False, True):
        days = [
            (now - first_view[p]).total_seconds() / 86400
            for p, lv in level_of.items()
            if lv == name and ("purchase" in types_of[p]) == bought
        ]
        label = "co mua   " if bought else "khong mua"
        if days:
            print(
                f"  {name:9} {label}: n={len(days):5}, trung vi {statistics.median(days):.1f}"
                f" ngay, nho nhat {min(days):.1f}"
            )
