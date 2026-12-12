from interactions.models import UserInteraction
from shopping.models import CartItem


def cart_quantities(user) -> dict[int, int]:
    return dict(CartItem.objects.filter(user=user).values_list("book_id", "quantity"))


def interactions(user, kind) -> list[int]:
    return sorted(
        UserInteraction.objects.filter(user=user, type=kind).values_list("book_id", flat=True)
    )
