import csv
from datetime import timedelta
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from menu.models import ContactMessage, FoodCategory, FoodItem, Restaurant
from orders.models import Coupon, CouponUsage, Order, OrderItem
from .forms import CategoryForm, CouponForm, FoodItemForm, OrderStatusForm, RestaurantForm


def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in with an administrator account.')
            return redirect(f'/accounts/login/?next={request.path}')
        if not request.user.is_staff:
            messages.error(request, 'Access denied. Administrator permissions are required.')
            return redirect('menu:home')
        return view_func(request, *args, **kwargs)
    return _wrapped


@admin_required
def overview_view(request):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    non_cancelled = Order.objects.exclude(order_status='cancelled')

    total_orders = Order.objects.count()
    today_orders = Order.objects.filter(created_at__gte=today_start).count()
    total_revenue = non_cancelled.aggregate(s=Sum('final_amount'))['s'] or Decimal('0.00')
    total_discount_given = non_cancelled.aggregate(s=Sum('discount_amount'))['s'] or Decimal('0.00')
    total_users = User.objects.count()
    total_foods = FoodItem.objects.count()
    total_categories = FoodCategory.objects.count()
    active_coupons = Coupon.objects.filter(is_active=True, valid_from__lte=now, valid_until__gte=now).count()
    unread_messages = ContactMessage.objects.filter(is_resolved=False).count()

    recent_orders = Order.objects.select_related('user').order_by('-created_at')[:8]

    status_counts_raw = Order.objects.values('order_status').annotate(count=Count('id'))
    status_map = {row['order_status']: row['count'] for row in status_counts_raw}
    status_breakdown = [
        (code, label, status_map.get(code, 0))
        for code, label in Order.ORDER_STATUS_CHOICES
    ]

    # Last 7 days sales for visual chart
    week_ago = today_start - timedelta(days=6)
    daily_sales_qs = (
        non_cancelled.filter(created_at__gte=week_ago)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(revenue=Sum('final_amount'), count=Count('id'))
        .order_by('day')
    )
    sales_lookup = {row['day']: row for row in daily_sales_qs}
    chart_labels = []
    chart_revenue = []
    chart_orders = []
    for i in range(7):
        d = (week_ago + timedelta(days=i)).date()
        chart_labels.append(d.strftime('%d %b'))
        row = sales_lookup.get(d)
        chart_revenue.append(float(row['revenue']) if row and row['revenue'] else 0.0)
        chart_orders.append(int(row['count']) if row else 0)

    return render(request, 'dashboard/overview.html', {
        'total_orders': total_orders,
        'today_orders': today_orders,
        'total_revenue': total_revenue,
        'total_discount_given': total_discount_given,
        'total_users': total_users,
        'total_foods': total_foods,
        'total_categories': total_categories,
        'active_coupons': active_coupons,
        'unread_messages': unread_messages,
        'recent_orders': recent_orders,
        'status_breakdown': status_breakdown,
        'chart_labels': chart_labels,
        'chart_revenue': chart_revenue,
        'chart_orders': chart_orders,
    })


# ---------------- Users ----------------
@admin_required
def users_list_view(request):
    query = request.GET.get('q', '').strip()
    users = User.objects.select_related('profile').annotate(
        order_count=Count('orders', distinct=True),
        total_spent=Sum('orders__final_amount', filter=~Q(orders__order_status='cancelled')),
    ).order_by('-date_joined')
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    return render(request, 'dashboard/users_list.html', {'users': users, 'query': query})


# ---------------- Categories ----------------
@admin_required
def categories_list_view(request):
    categories = FoodCategory.objects.annotate(item_count=Count('food_items')).order_by('display_order', 'name')
    return render(request, 'dashboard/categories_list.html', {'categories': categories})


@admin_required
def category_create_view(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f'Category "{cat.name}" created.')
            return redirect('dashboard:categories_list')
    else:
        form = CategoryForm()
    return render(request, 'dashboard/category_form.html', {'form': form, 'is_edit': False})


@admin_required
def category_edit_view(request, pk):
    category = get_object_or_404(FoodCategory, pk=pk)
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, f'Category "{category.name}" updated.')
            return redirect('dashboard:categories_list')
    else:
        form = CategoryForm(instance=category)
    return render(request, 'dashboard/category_form.html', {'form': form, 'is_edit': True, 'category': category})


@admin_required
@require_POST
def category_delete_view(request, pk):
    category = get_object_or_404(FoodCategory, pk=pk)
    name = category.name
    category.delete()
    messages.info(request, f'Category "{name}" deleted.')
    return redirect('dashboard:categories_list')


# ---------------- Food Items ----------------
@admin_required
def foods_list_view(request):
    query = request.GET.get('q', '').strip()
    cat_id = request.GET.get('category', '').strip()
    foods = FoodItem.objects.select_related('category', 'restaurant').order_by('-created_at')
    if query:
        foods = foods.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if cat_id.isdigit():
        foods = foods.filter(category_id=int(cat_id))
    categories = FoodCategory.objects.all()
    return render(request, 'dashboard/foods_list.html', {
        'foods': foods,
        'categories': categories,
        'query': query,
        'selected_cat': cat_id,
    })


@admin_required
def food_create_view(request):
    if request.method == 'POST':
        form = FoodItemForm(request.POST, request.FILES)
        if form.is_valid():
            food = form.save()
            messages.success(request, f'Food item "{food.name}" added to menu.')
            return redirect('dashboard:foods_list')
    else:
        form = FoodItemForm()
    return render(request, 'dashboard/food_form.html', {'form': form, 'is_edit': False})


@admin_required
def food_edit_view(request, pk):
    food = get_object_or_404(FoodItem, pk=pk)
    if request.method == 'POST':
        form = FoodItemForm(request.POST, request.FILES, instance=food)
        if form.is_valid():
            form.save()
            messages.success(request, f'Food item "{food.name}" updated.')
            return redirect('dashboard:foods_list')
    else:
        form = FoodItemForm(instance=food)
    return render(request, 'dashboard/food_form.html', {'form': form, 'is_edit': True, 'food': food})


@admin_required
@require_POST
def food_delete_view(request, pk):
    food = get_object_or_404(FoodItem, pk=pk)
    name = food.name
    food.delete()
    messages.info(request, f'Food item "{name}" deleted.')
    return redirect('dashboard:foods_list')


# ---------------- Restaurants ----------------
@admin_required
def restaurants_list_view(request):
    restaurants = Restaurant.objects.annotate(item_count=Count('food_items')).order_by('-rating', 'name')
    return render(request, 'dashboard/restaurants_list.html', {'restaurants': restaurants})


@admin_required
def restaurant_create_view(request):
    if request.method == 'POST':
        form = RestaurantForm(request.POST, request.FILES)
        if form.is_valid():
            rest = form.save()
            messages.success(request, f'Restaurant "{rest.name}" created.')
            return redirect('dashboard:restaurants_list')
    else:
        form = RestaurantForm()
    return render(request, 'dashboard/restaurant_form.html', {'form': form, 'is_edit': False})


@admin_required
def restaurant_edit_view(request, pk):
    rest = get_object_or_404(Restaurant, pk=pk)
    if request.method == 'POST':
        form = RestaurantForm(request.POST, request.FILES, instance=rest)
        if form.is_valid():
            form.save()
            messages.success(request, f'Restaurant "{rest.name}" updated.')
            return redirect('dashboard:restaurants_list')
    else:
        form = RestaurantForm(instance=rest)
    return render(request, 'dashboard/restaurant_form.html', {'form': form, 'is_edit': True, 'restaurant': rest})


@admin_required
@require_POST
def restaurant_delete_view(request, pk):
    rest = get_object_or_404(Restaurant, pk=pk)
    name = rest.name
    rest.delete()
    messages.info(request, f'Restaurant "{name}" deleted.')
    return redirect('dashboard:restaurants_list')


# ---------------- Orders ----------------
@admin_required
def orders_list_view(request):
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()
    orders = Order.objects.select_related('user').prefetch_related('items').order_by('-created_at')
    if status_filter:
        orders = orders.filter(order_status=status_filter)
    if query:
        orders = orders.filter(
            Q(order_id__icontains=query)
            | Q(full_name__icontains=query)
            | Q(phone__icontains=query)
            | Q(user__username__icontains=query)
        )
    return render(request, 'dashboard/orders_list.html', {
        'orders': orders,
        'status_filter': status_filter,
        'query': query,
        'status_choices': Order.ORDER_STATUS_CHOICES,
    })


@admin_required
def order_detail_view(request, order_id):
    order = get_object_or_404(Order.objects.select_related('user').prefetch_related('items'), order_id=order_id)
    payment = getattr(order, 'payment', None)
    if request.method == 'POST':
        form = OrderStatusForm(request.POST, instance=order)
        if form.is_valid():
            updated = form.save()
            if payment and updated.payment_status == 'paid' and payment.status != 'success':
                payment.status = 'success'
                payment.save(update_fields=['status', 'updated_at'])
            messages.success(request, f'Order {order.order_id} status updated to {order.get_order_status_display()}.')
            return redirect('dashboard:order_detail', order_id=order.order_id)
    else:
        form = OrderStatusForm(instance=order)

    return render(request, 'dashboard/order_detail.html', {
        'order': order,
        'payment': payment,
        'form': form,
    })


# ---------------- Coupons ----------------
@admin_required
def coupons_list_view(request):
    coupons = Coupon.objects.annotate(
        used_count=Count('usages'),
        total_savings=Sum('usages__discount_amount'),
    ).order_by('-created_at')
    return render(request, 'dashboard/coupons_list.html', {'coupons': coupons})


@admin_required
def coupon_create_view(request):
    if request.method == 'POST':
        form = CouponForm(request.POST)
        if form.is_valid():
            coupon = form.save()
            messages.success(request, f'Coupon "{coupon.code}" created successfully.')
            return redirect('dashboard:coupons_list')
    else:
        form = CouponForm()
    return render(request, 'dashboard/coupon_form.html', {'form': form, 'is_edit': False})


@admin_required
def coupon_edit_view(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    if request.method == 'POST':
        form = CouponForm(request.POST, instance=coupon)
        if form.is_valid():
            form.save()
            messages.success(request, f'Coupon "{coupon.code}" updated.')
            return redirect('dashboard:coupons_list')
    else:
        form = CouponForm(instance=coupon)
    return render(request, 'dashboard/coupon_form.html', {'form': form, 'is_edit': True, 'coupon': coupon})


@admin_required
@require_POST
def coupon_delete_view(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    code = coupon.code
    coupon.delete()
    messages.info(request, f'Coupon "{code}" deleted.')
    return redirect('dashboard:coupons_list')


# ---------------- Sales Reports ----------------
@admin_required
def sales_report_view(request):
    date_from = request.GET.get('from', '').strip()
    date_to = request.GET.get('to', '').strip()

    orders_qs = Order.objects.exclude(order_status='cancelled')
    if date_from:
        orders_qs = orders_qs.filter(created_at__date__gte=date_from)
    if date_to:
        orders_qs = orders_qs.filter(created_at__date__lte=date_to)

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="mealmet_sales_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Order ID', 'Date', 'Customer', 'Phone', 'Subtotal', 'Delivery', 'Discount', 'Coupon', 'Final Amount', 'Payment', 'Status'])
        for o in orders_qs.order_by('-created_at'):
            writer.writerow([
                o.order_id,
                timezone.localtime(o.created_at).strftime('%Y-%m-%d %H:%M'),
                o.full_name,
                o.phone,
                o.subtotal,
                o.delivery_charge,
                o.discount_amount,
                o.coupon_code_snapshot,
                o.final_amount,
                o.get_payment_method_display(),
                o.get_order_status_display(),
            ])
        return response

    summary = orders_qs.aggregate(
        total_orders=Count('id'),
        gross_subtotal=Sum('subtotal'),
        total_delivery=Sum('delivery_charge'),
        total_discount=Sum('discount_amount'),
        net_revenue=Sum('final_amount'),
    )

    top_items = (
        OrderItem.objects.filter(order__in=orders_qs)
        .values('item_name')
        .annotate(qty_sold=Sum('quantity'), revenue=Sum('line_total'))
        .order_by('-qty_sold')[:10]
    )

    coupon_stats = (
        CouponUsage.objects.filter(order__in=orders_qs)
        .values('coupon__code')
        .annotate(uses=Count('id'), total_discount=Sum('discount_amount'))
        .order_by('-uses')
    )

    payment_split = (
        orders_qs.values('payment_method')
        .annotate(count=Count('id'), total=Sum('final_amount'))
    )

    return render(request, 'dashboard/sales_report.html', {
        'summary': summary,
        'top_items': top_items,
        'coupon_stats': coupon_stats,
        'payment_split': payment_split,
        'date_from': date_from,
        'date_to': date_to,
        'orders': orders_qs.order_by('-created_at')[:30],
    })


# ---------------- Contact Messages ----------------
@admin_required
def messages_list_view(request):
    msgs = ContactMessage.objects.all().order_by('is_resolved', '-created_at')
    return render(request, 'dashboard/messages_list.html', {'contact_messages': msgs})


@admin_required
@require_POST
def message_toggle_resolved_view(request, pk):
    msg = get_object_or_404(ContactMessage, pk=pk)
    msg.is_resolved = not msg.is_resolved
    msg.save(update_fields=['is_resolved'])
    messages.success(request, 'Message status updated.')
    return redirect('dashboard:messages_list')
