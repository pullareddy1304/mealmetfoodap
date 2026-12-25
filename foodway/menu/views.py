from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from orders.models import Coupon
from .forms import ContactForm
from .models import FoodCategory, FoodItem, Restaurant


def home_view(request):
    now = timezone.now()
    categories = FoodCategory.objects.filter(is_active=True).order_by('display_order', 'name')
    trending_foods = (
        FoodItem.objects.filter(is_available=True, is_trending=True)
        .select_related('category', 'restaurant')[:8]
    )
    if not trending_foods:
        trending_foods = (
            FoodItem.objects.filter(is_available=True)
            .select_related('category', 'restaurant')[:8]
        )

    bestseller_foods = (
        FoodItem.objects.filter(is_available=True, is_bestseller=True)
        .select_related('category', 'restaurant')[:4]
    )
    bestseller_restaurants = Restaurant.objects.filter(is_active=True, is_bestseller=True)[:6]
    today_offers = Coupon.objects.filter(
        is_active=True,
        valid_from__lte=now,
        valid_until__gte=now,
    ).order_by('-is_featured_offer', 'min_order_amount')[:6]

    return render(request, 'menu/home.html', {
        'categories': categories,
        'trending_foods': trending_foods,
        'bestseller_foods': bestseller_foods,
        'bestseller_restaurants': bestseller_restaurants,
        'today_offers': today_offers,
    })


def menu_view(request):
    categories = FoodCategory.objects.filter(is_active=True).order_by('display_order', 'name')
    foods = FoodItem.objects.filter(is_available=True).select_related('category', 'restaurant')

    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    restaurant_slug = request.GET.get('restaurant', '').strip()
    diet = request.GET.get('diet', '').strip()
    sort = request.GET.get('sort', 'popular').strip()

    active_category = None
    active_restaurant = None

    if query:
        foods = foods.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
            | Q(restaurant__name__icontains=query)
        )

    if category_slug:
        active_category = get_object_or_404(FoodCategory, slug=category_slug, is_active=True)
        foods = foods.filter(category=active_category)

    if restaurant_slug:
        active_restaurant = get_object_or_404(Restaurant, slug=restaurant_slug, is_active=True)
        foods = foods.filter(restaurant=active_restaurant)

    if diet == 'veg':
        foods = foods.filter(is_veg=True)
    elif diet == 'nonveg':
        foods = foods.filter(is_veg=False)

    if sort == 'price_low':
        foods = foods.order_by('price')
    elif sort == 'price_high':
        foods = foods.order_by('-price')
    elif sort == 'rating':
        foods = foods.order_by('-rating', '-review_count')
    else:
        foods = foods.order_by('-is_trending', '-is_bestseller', '-rating')

    return render(request, 'menu/menu.html', {
        'categories': categories,
        'foods': foods,
        'query': query,
        'active_category': active_category,
        'active_restaurant': active_restaurant,
        'diet': diet,
        'sort': sort,
        'result_count': foods.count(),
    })


def food_detail_view(request, slug):
    food = get_object_or_404(
        FoodItem.objects.select_related('category', 'restaurant'),
        slug=slug,
    )
    related_foods = (
        FoodItem.objects.filter(category=food.category, is_available=True)
        .exclude(pk=food.pk)
        .select_related('category', 'restaurant')[:4]
    )
    return render(request, 'menu/food_detail.html', {
        'food': food,
        'related_foods': related_foods,
    })


def about_view(request):
    stats = {
        'restaurants': Restaurant.objects.filter(is_active=True).count(),
        'dishes': FoodItem.objects.filter(is_available=True).count(),
        'categories': FoodCategory.objects.filter(is_active=True).count(),
    }
    return render(request, 'menu/about.html', {'stats': stats})


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Thank you for reaching out! Our MealMet support team will respond shortly.')
            return redirect('menu:contact')
        messages.error(request, 'Please check the form fields and try again.')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
                'phone': getattr(getattr(request.user, 'profile', None), 'phone', ''),
            }
        form = ContactForm(initial=initial)

    return render(request, 'menu/contact.html', {'form': form})
