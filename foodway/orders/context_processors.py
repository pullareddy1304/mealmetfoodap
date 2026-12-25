from django.utils import timezone

from menu.models import FoodCategory
from .models import CartItem, Coupon


def mealmet_globals(request):
    cart_item_count = 0
    if request.user.is_authenticated:
        cart_item_count = sum(
            CartItem.objects.filter(cart__user=request.user, food_item__is_available=True)
            .values_list('quantity', flat=True)
        )

    now = timezone.now()
    active_offer_count = Coupon.objects.filter(
        is_active=True,
        valid_from__lte=now,
        valid_until__gte=now,
    ).count()

    nav_categories = FoodCategory.objects.filter(is_active=True).order_by('display_order', 'name')[:8]

    return {
        'cart_item_count': cart_item_count,
        'active_offer_count': active_offer_count,
        'nav_categories': nav_categories,
        'brand_name': 'MealMet',
    }
