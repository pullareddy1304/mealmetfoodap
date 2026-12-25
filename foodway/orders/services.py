from decimal import Decimal
from django.conf import settings
from django.utils import timezone

from .models import Cart, Coupon, CouponUsage, Order


def get_or_create_user_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def calculate_delivery_charge(subtotal: Decimal) -> Decimal:
    subtotal = Decimal(subtotal)
    if subtotal <= Decimal('0.00'):
        return Decimal('0.00')
    threshold = Decimal(str(getattr(settings, 'MEALMET_FREE_DELIVERY_THRESHOLD', 499)))
    if subtotal >= threshold:
        return Decimal('0.00')
    return Decimal(str(getattr(settings, 'MEALMET_STANDARD_DELIVERY_CHARGE', 40)))


def validate_coupon_for_user(code: str, user, subtotal: Decimal):
    """
    Validates a coupon strictly on the backend.
    Returns tuple: (coupon_or_None, discount_amount_Decimal, error_message_str)
    """
    raw_code = (code or '').strip().upper()
    if not raw_code:
        return None, Decimal('0.00'), 'Please enter a coupon code.'

    try:
        coupon = Coupon.objects.get(code=raw_code)
    except Coupon.DoesNotExist:
        return None, Decimal('0.00'), f'Coupon "{raw_code}" is invalid or does not exist.'

    if not coupon.is_active:
        return None, Decimal('0.00'), f'Coupon "{coupon.code}" is currently inactive.'

    now = timezone.now()
    if now < coupon.valid_from:
        return None, Decimal('0.00'), f'Coupon "{coupon.code}" is not active yet.'

    if now > coupon.valid_until:
        return None, Decimal('0.00'), f'Coupon "{coupon.code}" has expired.'

    subtotal = Decimal(subtotal)
    if subtotal <= Decimal('0.00'):
        return None, Decimal('0.00'), 'Add items to your cart before applying a coupon.'

    if subtotal < coupon.min_order_amount:
        diff = (coupon.min_order_amount - subtotal).quantize(Decimal('0.01'))
        return (
            None,
            Decimal('0.00'),
            f'Minimum order of ₹{coupon.min_order_amount:.0f} required for {coupon.code}. Add ₹{diff:.0f} more.',
        )

    # Global usage limit check
    if coupon.usage_limit is not None:
        if coupon.usages.count() >= coupon.usage_limit:
            return None, Decimal('0.00'), f'Coupon "{coupon.code}" has reached its maximum redemptions.'

    # Per-user checks
    if user and user.is_authenticated:
        # First-order-only check (ignore cancelled orders)
        if coupon.is_first_order_only:
            has_prior_order = Order.objects.filter(user=user).exclude(order_status='cancelled').exists()
            if has_prior_order:
                return (
                    None,
                    Decimal('0.00'),
                    f'Coupon "{coupon.code}" is valid only on your first order.',
                )

        # Per-user usage limit (one-time usage enforcement; exclude cancelled orders)
        user_uses = (
            CouponUsage.objects.filter(coupon=coupon, user=user)
            .exclude(order__order_status='cancelled')
            .count()
        )
        if coupon.per_user_limit and user_uses >= coupon.per_user_limit:
            return (
                None,
                Decimal('0.00'),
                f'You have already used coupon "{coupon.code}" (limit: {coupon.per_user_limit} time(s) per user).',
            )

    discount_amount = coupon.compute_discount(subtotal)
    return coupon, discount_amount, ''


def compute_cart_totals(cart: Cart):
    """
    Computes all cart financials server-side from database FoodItem prices.
    Never trusts any client-provided price or discount value.
    """
    items = list(cart.items.select_related('food_item', 'food_item__category', 'food_item__restaurant'))
    subtotal = sum((item.line_total for item in items if item.food_item.is_available), Decimal('0.00'))
    item_count = sum(item.quantity for item in items if item.food_item.is_available)

    delivery_charge = calculate_delivery_charge(subtotal)
    threshold = Decimal(str(getattr(settings, 'MEALMET_FREE_DELIVERY_THRESHOLD', 499)))
    free_delivery_remaining = max(Decimal('0.00'), threshold - subtotal) if subtotal > 0 else threshold

    applied_coupon = cart.applied_coupon
    discount_amount = Decimal('0.00')
    coupon_error = ''

    if applied_coupon:
        valid_coupon, discount_amount, coupon_error = validate_coupon_for_user(
            applied_coupon.code, cart.user, subtotal
        )
        if not valid_coupon:
            # Automatically clear discount so user can never get an invalid discount
            applied_coupon = None
            discount_amount = Decimal('0.00')

    final_amount = max(Decimal('0.00'), subtotal + delivery_charge - discount_amount).quantize(Decimal('0.01'))

    return {
        'items': items,
        'item_count': item_count,
        'subtotal': subtotal.quantize(Decimal('0.01')),
        'delivery_charge': delivery_charge.quantize(Decimal('0.01')),
        'free_delivery_threshold': threshold,
        'free_delivery_remaining': free_delivery_remaining.quantize(Decimal('0.01')),
        'applied_coupon': applied_coupon,
        'raw_cart_coupon': cart.applied_coupon,
        'discount_amount': discount_amount.quantize(Decimal('0.01')),
        'coupon_error': coupon_error,
        'final_amount': final_amount,
    }


def get_eligible_coupons_for_cart(user, subtotal: Decimal):
    """Returns active, unexpired coupons annotated with eligibility info for display."""
    now = timezone.now()
    coupons = Coupon.objects.filter(
        is_active=True,
        valid_from__lte=now,
        valid_until__gte=now,
    ).order_by('min_order_amount', 'code')

    results = []
    for coupon in coupons:
        valid_coupon, est_discount, reason = validate_coupon_for_user(coupon.code, user, subtotal)
        results.append({
            'coupon': coupon,
            'is_eligible': bool(valid_coupon),
            'estimated_discount': est_discount,
            'ineligible_reason': reason,
        })
    return results
