import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import DeliveryAddress
from menu.models import FoodItem
from .forms import CheckoutForm
from .models import CartItem, Coupon, CouponUsage, Order, OrderItem, Payment
from .razorpay_service import create_razorpay_order, verify_razorpay_signature
from .services import (
    compute_cart_totals,
    get_eligible_coupons_for_cart,
    get_or_create_user_cart,
    validate_coupon_for_user,
)


def _is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')


def offers_view(request):
    now = timezone.now()
    active_coupons = Coupon.objects.filter(
        is_active=True,
        valid_from__lte=now,
        valid_until__gte=now,
    ).order_by('-is_featured_offer', 'min_order_amount', 'code')

    annotated = []
    user_subtotal = Decimal('0.00')
    if request.user.is_authenticated:
        cart = get_or_create_user_cart(request.user)
        totals = compute_cart_totals(cart)
        user_subtotal = totals['subtotal']
        annotated = get_eligible_coupons_for_cart(request.user, user_subtotal)
    else:
        for coupon in active_coupons:
            annotated.append({
                'coupon': coupon,
                'is_eligible': False,
                'estimated_discount': Decimal('0.00'),
                'ineligible_reason': 'Login to check eligibility and apply.',
            })

    return render(request, 'orders/offers.html', {
        'offer_cards': annotated,
        'user_subtotal': user_subtotal,
    })


@login_required
def cart_view(request):
    cart = get_or_create_user_cart(request.user)
    totals = compute_cart_totals(cart)

    # Clear invalid coupon silently with a friendly warning so DB stays clean
    if totals['raw_cart_coupon'] and not totals['applied_coupon'] and totals['coupon_error']:
        messages.warning(request, totals['coupon_error'])
        cart.applied_coupon = None
        cart.save(update_fields=['applied_coupon', 'updated_at'])

    available_coupons = get_eligible_coupons_for_cart(request.user, totals['subtotal'])

    return render(request, 'orders/cart.html', {
        'cart': cart,
        'totals': totals,
        'available_coupons': available_coupons,
    })


@login_required
@require_POST
def add_to_cart_view(request, food_id):
    food = get_object_or_404(FoodItem, pk=food_id, is_available=True)
    cart = get_or_create_user_cart(request.user)

    try:
        qty = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1
    qty = max(1, min(qty, 20))

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        food_item=food,
        defaults={'quantity': qty},
    )
    if not created:
        cart_item.quantity = min(cart_item.quantity + qty, 20)
        cart_item.save(update_fields=['quantity'])

    totals = compute_cart_totals(cart)
    msg = f'Added {food.name} to your cart!'

    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'message': msg,
            'cart_item_count': totals['item_count'],
            'subtotal': str(totals['subtotal']),
            'item_qty': cart_item.quantity,
        })

    messages.success(request, msg)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('orders:cart')


@login_required
@require_POST
def update_cart_item_view(request, item_id):
    cart = get_or_create_user_cart(request.user)
    cart_item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    action = request.POST.get('action', '')

    if action == 'increase':
        cart_item.quantity = min(cart_item.quantity + 1, 20)
        cart_item.save(update_fields=['quantity'])
    elif action == 'decrease':
        if cart_item.quantity <= 1:
            cart_item.delete()
            cart_item = None
        else:
            cart_item.quantity -= 1
            cart_item.save(update_fields=['quantity'])
    else:
        try:
            qty = int(request.POST.get('quantity', cart_item.quantity))
        except (TypeError, ValueError):
            qty = cart_item.quantity
        if qty <= 0:
            cart_item.delete()
            cart_item = None
        else:
            cart_item.quantity = min(qty, 20)
            cart_item.save(update_fields=['quantity'])

    totals = compute_cart_totals(cart)
    if totals['raw_cart_coupon'] and not totals['applied_coupon']:
        cart.applied_coupon = None
        cart.save(update_fields=['applied_coupon', 'updated_at'])

    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'removed': cart_item is None,
            'item_qty': cart_item.quantity if cart_item else 0,
            'item_line_total': str(cart_item.line_total) if cart_item else '0.00',
            'cart_item_count': totals['item_count'],
            'subtotal': str(totals['subtotal']),
            'delivery_charge': str(totals['delivery_charge']),
            'discount_amount': str(totals['discount_amount']),
            'final_amount': str(totals['final_amount']),
            'free_delivery_remaining': str(totals['free_delivery_remaining']),
            'applied_coupon_code': totals['applied_coupon'].code if totals['applied_coupon'] else '',
            'coupon_error': totals['coupon_error'],
        })

    if totals['coupon_error']:
        messages.warning(request, totals['coupon_error'])
    return redirect('orders:cart')


@login_required
@require_POST
def remove_cart_item_view(request, item_id):
    cart = get_or_create_user_cart(request.user)
    cart_item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    name = cart_item.food_item.name
    cart_item.delete()

    totals = compute_cart_totals(cart)
    if totals['raw_cart_coupon'] and not totals['applied_coupon']:
        cart.applied_coupon = None
        cart.save(update_fields=['applied_coupon', 'updated_at'])

    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'message': f'Removed {name} from cart.',
            'cart_item_count': totals['item_count'],
            'subtotal': str(totals['subtotal']),
            'delivery_charge': str(totals['delivery_charge']),
            'discount_amount': str(totals['discount_amount']),
            'final_amount': str(totals['final_amount']),
            'applied_coupon_code': totals['applied_coupon'].code if totals['applied_coupon'] else '',
            'coupon_error': totals['coupon_error'],
        })

    messages.info(request, f'Removed {name} from your cart.')
    return redirect('orders:cart')


@login_required
@require_POST
def apply_coupon_view(request):
    cart = get_or_create_user_cart(request.user)
    code = request.POST.get('coupon_code', '').strip().upper()
    totals = compute_cart_totals(cart)

    coupon, discount, error = validate_coupon_for_user(code, request.user, totals['subtotal'])

    if error or not coupon:
        if _is_ajax(request):
            return JsonResponse({'ok': False, 'message': error}, status=400)
        messages.error(request, error)
    else:
        cart.applied_coupon = coupon
        cart.save(update_fields=['applied_coupon', 'updated_at'])
        new_totals = compute_cart_totals(cart)
        success_msg = f'Coupon {coupon.code} applied! You saved ₹{discount:.2f}.'
        if _is_ajax(request):
            return JsonResponse({
                'ok': True,
                'message': success_msg,
                'code': coupon.code,
                'discount_amount': str(new_totals['discount_amount']),
                'final_amount': str(new_totals['final_amount']),
            })
        messages.success(request, success_msg)

    next_url = request.POST.get('next', 'orders:cart')
    if next_url.startswith('/'):
        return redirect(next_url)
    return redirect('orders:cart')


@login_required
@require_POST
def remove_coupon_view(request):
    cart = get_or_create_user_cart(request.user)
    if cart.applied_coupon:
        code = cart.applied_coupon.code
        cart.applied_coupon = None
        cart.save(update_fields=['applied_coupon', 'updated_at'])
        msg = f'Coupon {code} removed.'
    else:
        msg = 'No coupon was applied.'

    if _is_ajax(request):
        totals = compute_cart_totals(cart)
        return JsonResponse({
            'ok': True,
            'message': msg,
            'discount_amount': str(totals['discount_amount']),
            'final_amount': str(totals['final_amount']),
        })

    messages.info(request, msg)
    next_url = request.POST.get('next', 'orders:cart')
    if next_url.startswith('/'):
        return redirect(next_url)
    return redirect('orders:cart')


@login_required
def checkout_view(request):
    cart = get_or_create_user_cart(request.user)
    totals = compute_cart_totals(cart)

    if totals['item_count'] == 0:
        messages.warning(request, 'Your cart is empty. Add delicious food before checking out!')
        return redirect('menu:menu')

    if totals['raw_cart_coupon'] and not totals['applied_coupon'] and totals['coupon_error']:
        messages.warning(request, totals['coupon_error'])
        cart.applied_coupon = None
        cart.save(update_fields=['applied_coupon', 'updated_at'])

    saved_addresses = request.user.addresses.all()
    default_addr = saved_addresses.filter(is_default=True).first() or saved_addresses.first()

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            # STRICT SERVER-SIDE RE-CALCULATION inside atomic transaction
            with transaction.atomic():
                cart = get_or_create_user_cart(request.user)
                totals = compute_cart_totals(cart)
                if totals['item_count'] == 0:
                    messages.error(request, 'Your cart is empty.')
                    return redirect('menu:menu')

                # Double-check coupon validity at exact moment of order placement
                valid_coupon = None
                discount_amount = Decimal('0.00')
                if cart.applied_coupon:
                    valid_coupon, discount_amount, coupon_err = validate_coupon_for_user(
                        cart.applied_coupon.code, request.user, totals['subtotal']
                    )
                    if not valid_coupon:
                        cart.applied_coupon = None
                        cart.save(update_fields=['applied_coupon', 'updated_at'])
                        messages.error(request, f'Coupon could not be applied: {coupon_err}')
                        return redirect('orders:checkout')

                subtotal = totals['subtotal']
                delivery_charge = totals['delivery_charge']
                final_amount = max(Decimal('0.00'), subtotal + delivery_charge - discount_amount).quantize(Decimal('0.01'))
                payment_method = form.cleaned_data['payment_method']

                order = Order.objects.create(
                    user=request.user,
                    full_name=form.cleaned_data['full_name'].strip(),
                    email=form.cleaned_data['email'].strip(),
                    phone=form.cleaned_data['phone'],
                    address_line=form.cleaned_data['address_line'].strip(),
                    landmark=form.cleaned_data['landmark'].strip(),
                    city=form.cleaned_data['city'].strip(),
                    state=form.cleaned_data['state'].strip(),
                    pincode=form.cleaned_data['pincode'],
                    delivery_notes=form.cleaned_data['delivery_notes'].strip(),
                    subtotal=subtotal,
                    delivery_charge=delivery_charge,
                    discount_amount=discount_amount,
                    final_amount=final_amount,
                    coupon=valid_coupon,
                    coupon_code_snapshot=valid_coupon.code if valid_coupon else '',
                    payment_method=payment_method,
                    payment_status='pending',
                    order_status='placed',
                )

                for cart_item in totals['items']:
                    if not cart_item.food_item.is_available:
                        continue
                    OrderItem.objects.create(
                        order=order,
                        food_item=cart_item.food_item,
                        item_name=cart_item.food_item.name,
                        item_price=cart_item.food_item.price,
                        quantity=cart_item.quantity,
                        line_total=cart_item.line_total,
                    )

                if valid_coupon and discount_amount > 0:
                    CouponUsage.objects.create(
                        coupon=valid_coupon,
                        user=request.user,
                        order=order,
                        discount_amount=discount_amount,
                    )

                if form.cleaned_data.get('save_address'):
                    DeliveryAddress.objects.create(
                        user=request.user,
                        label='Home',
                        recipient_name=form.cleaned_data['full_name'].strip(),
                        phone=form.cleaned_data['phone'],
                        address_line=form.cleaned_data['address_line'].strip(),
                        landmark=form.cleaned_data['landmark'].strip(),
                        city=form.cleaned_data['city'].strip(),
                        state=form.cleaned_data['state'].strip(),
                        pincode=form.cleaned_data['pincode'],
                        is_default=not saved_addresses.exists(),
                    )

                if payment_method == 'cod':
                    Payment.objects.create(
                        order=order,
                        gateway='cod',
                        amount=final_amount,
                        currency='INR',
                        status='pending',
                        is_test_mode=False,
                    )
                    cart.items.all().delete()
                    cart.applied_coupon = None
                    cart.save(update_fields=['applied_coupon', 'updated_at'])
                    messages.success(request, f'Order {order.order_id} placed successfully!')
                    return redirect('orders:order_confirmation', order_id=order.order_id)

                # Razorpay Test Mode path
                try:
                    rzp_order = create_razorpay_order(final_amount, order.order_id)
                except RuntimeError as exc:
                    messages.error(request, str(exc))
                    raise

                Payment.objects.create(
                    order=order,
                    gateway='razorpay',
                    gateway_order_id=rzp_order['id'],
                    amount=final_amount,
                    currency=rzp_order['currency'],
                    status='pending',
                    is_test_mode=True,
                )
                cart.items.all().delete()
                cart.applied_coupon = None
                cart.save(update_fields=['applied_coupon', 'updated_at'])

                return redirect('orders:razorpay_checkout', order_id=order.order_id)

        messages.error(request, 'Please fill in all required delivery details correctly.')
    else:
        initial = {
            'full_name': default_addr.recipient_name if default_addr else (request.user.get_full_name() or request.user.username),
            'email': request.user.email,
            'phone': default_addr.phone if default_addr else getattr(getattr(request.user, 'profile', None), 'phone', ''),
            'address_line': default_addr.address_line if default_addr else '',
            'landmark': default_addr.landmark if default_addr else '',
            'city': default_addr.city if default_addr else getattr(getattr(request.user, 'profile', None), 'default_city', 'Bengaluru'),
            'state': default_addr.state if default_addr else 'Karnataka',
            'pincode': default_addr.pincode if default_addr else '',
            'payment_method': 'cod',
        }
        form = CheckoutForm(initial=initial)

    available_coupons = get_eligible_coupons_for_cart(request.user, totals['subtotal'])

    return render(request, 'orders/checkout.html', {
        'form': form,
        'totals': totals,
        'saved_addresses': saved_addresses,
        'available_coupons': available_coupons,
    })


@login_required
def razorpay_checkout_view(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    payment = get_object_or_404(Payment, order=order)
    if payment.status == 'success':
        return redirect('orders:order_confirmation', order_id=order.order_id)

    is_simulated = payment.gateway_order_id.startswith('order_test_')
    key_id = getattr(settings, 'RAZORPAY_KEY_ID', '') or 'rzp_test_mealmet_demo'
    amount_paise = int((order.final_amount * Decimal('100')).quantize(Decimal('1')))

    return render(request, 'orders/razorpay_checkout.html', {
        'order': order,
        'payment': payment,
        'is_simulated': is_simulated,
        'razorpay_key_id': key_id,
        'amount_paise': amount_paise,
    })


@login_required
@require_POST
def razorpay_verify_view(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    payment = get_object_or_404(Payment, order=order)

    rzp_order_id = request.POST.get('razorpay_order_id', '')
    rzp_payment_id = request.POST.get('razorpay_payment_id', '')
    rzp_signature = request.POST.get('razorpay_signature', '')

    if rzp_order_id != payment.gateway_order_id:
        payment.status = 'failed'
        payment.save(update_fields=['status', 'updated_at'])
        order.payment_status = 'failed'
        order.save(update_fields=['payment_status', 'updated_at'])
        messages.error(request, 'Payment verification failed: order ID mismatch.')
        return redirect('orders:razorpay_checkout', order_id=order.order_id)

    if verify_razorpay_signature(rzp_order_id, rzp_payment_id, rzp_signature):
        payment.gateway_payment_id = rzp_payment_id
        payment.gateway_signature = rzp_signature
        payment.status = 'success'
        payment.save(update_fields=['gateway_payment_id', 'gateway_signature', 'status', 'updated_at'])
        order.payment_status = 'paid'
        order.order_status = 'confirmed'
        order.save(update_fields=['payment_status', 'order_status', 'updated_at'])
        messages.success(request, f'Payment verified! Order {order.order_id} is confirmed.')
        return redirect('orders:order_confirmation', order_id=order.order_id)

    payment.status = 'failed'
    payment.save(update_fields=['status', 'updated_at'])
    order.payment_status = 'failed'
    order.save(update_fields=['payment_status', 'updated_at'])
    messages.error(request, 'Payment signature verification failed. Please retry.')
    return redirect('orders:razorpay_checkout', order_id=order.order_id)


@login_required
@require_POST
def razorpay_simulate_view(request, order_id):
    """Only allowed when DEBUG=True and payment is running in simulated test mode."""
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    payment = get_object_or_404(Payment, order=order)

    if not (settings.DEBUG and payment.gateway_order_id.startswith('order_test_')):
        messages.error(request, 'Simulated payment is disabled in live/configured mode.')
        return redirect('orders:order_detail', order_id=order.order_id)

    outcome = request.POST.get('outcome', 'success')
    if outcome == 'success':
        payment.gateway_payment_id = f'pay_test_{uuid.uuid4().hex[:14]}'
        payment.gateway_signature = 'simulated_test_mode_verified'
        payment.status = 'success'
        payment.save(update_fields=['gateway_payment_id', 'gateway_signature', 'status', 'updated_at'])
        order.payment_status = 'paid'
        order.order_status = 'confirmed'
        order.save(update_fields=['payment_status', 'order_status', 'updated_at'])
        messages.success(request, f'Test payment successful! Order {order.order_id} is confirmed.')
        return redirect('orders:order_confirmation', order_id=order.order_id)

    payment.status = 'failed'
    payment.save(update_fields=['status', 'updated_at'])
    order.payment_status = 'failed'
    order.save(update_fields=['payment_status', 'updated_at'])
    messages.error(request, 'Test payment was marked as failed. You can retry anytime.')
    return redirect('orders:razorpay_checkout', order_id=order.order_id)


@login_required
def order_confirmation_view(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related('items'), order_id=order_id, user=request.user)
    payment = getattr(order, 'payment', None)
    return render(request, 'orders/order_confirmation.html', {
        'order': order,
        'payment': payment,
    })


@login_required
def order_history_view(request):
    status_filter = request.GET.get('status', '').strip()
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    if status_filter:
        orders = orders.filter(order_status=status_filter)
    return render(request, 'orders/order_history.html', {
        'orders': orders,
        'status_filter': status_filter,
        'status_choices': Order.ORDER_STATUS_CHOICES,
    })


@login_required
def order_detail_view(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related('items', 'items__food_item'), order_id=order_id, user=request.user)
    payment = getattr(order, 'payment', None)
    steps = [
        ('placed', 'Order Placed', 'bi-bag-check'),
        ('confirmed', 'Confirmed', 'bi-patch-check'),
        ('preparing', 'Preparing', 'bi-fire'),
        ('out_for_delivery', 'Out for Delivery', 'bi-scooter'),
        ('delivered', 'Delivered', 'bi-house-heart'),
    ]
    return render(request, 'orders/order_detail.html', {
        'order': order,
        'payment': payment,
        'steps': steps,
    })


@login_required
@require_POST
def cancel_order_view(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    if not order.can_cancel:
        messages.error(request, 'Sorry, this order is already being prepared or delivered and cannot be cancelled.')
        return redirect('orders:order_detail', order_id=order.order_id)

    order.order_status = 'cancelled'
    if order.payment_status == 'paid':
        order.payment_status = 'refunded'
    order.save(update_fields=['order_status', 'payment_status', 'updated_at'])
    messages.info(request, f'Order {order.order_id} has been cancelled.')
    return redirect('orders:order_detail', order_id=order.order_id)
