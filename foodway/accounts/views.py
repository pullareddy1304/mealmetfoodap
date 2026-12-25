from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import DeliveryAddressForm, MealMetLoginForm, MealMetRegisterForm, ProfileUpdateForm, UserUpdateForm
from .models import DeliveryAddress, Profile


def register_view(request):
    if request.user.is_authenticated:
        return redirect('menu:home')

    if request.method == 'POST':
        form = MealMetRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to MealMet, {user.first_name or user.username}! Use FIRSTORDER for 30% off your first meal.')
            return redirect('menu:home')
        messages.error(request, 'Please correct the errors below to create your account.')
    else:
        form = MealMetRegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('menu:home')

    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST':
        form = MealMetLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            if user.is_staff:
                return redirect('dashboard:overview')
            return redirect('menu:home')
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = MealMetLoginForm(request)

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out safely. Come back hungry soon!')
    return redirect('menu:home')


@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the highlighted errors.')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    addresses = request.user.addresses.all()
    recent_orders = request.user.orders.all()[:5]

    return render(request, 'accounts/profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
        'addresses': addresses,
        'recent_orders': recent_orders,
    })


@login_required
def add_address_view(request):
    if request.method == 'POST':
        form = DeliveryAddressForm(request.POST)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            if not request.user.addresses.exists():
                addr.is_default = True
            addr.save()
            messages.success(request, 'Delivery address saved.')
            next_url = request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('accounts:profile')
    else:
        initial = {
            'recipient_name': request.user.get_full_name() or request.user.username,
            'phone': getattr(getattr(request.user, 'profile', None), 'phone', ''),
            'city': getattr(getattr(request.user, 'profile', None), 'default_city', 'Bengaluru'),
        }
        form = DeliveryAddressForm(initial=initial)

    return render(request, 'accounts/address_form.html', {'form': form, 'is_edit': False})


@login_required
def edit_address_view(request, pk):
    address = get_object_or_404(DeliveryAddress, pk=pk, user=request.user)
    if request.method == 'POST':
        form = DeliveryAddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, 'Delivery address updated.')
            return redirect('accounts:profile')
    else:
        form = DeliveryAddressForm(instance=address)
    return render(request, 'accounts/address_form.html', {'form': form, 'is_edit': True, 'address': address})


@login_required
@require_POST
def delete_address_view(request, pk):
    address = get_object_or_404(DeliveryAddress, pk=pk, user=request.user)
    address.delete()
    messages.info(request, 'Delivery address removed.')
    return redirect('accounts:profile')


@login_required
@require_POST
def set_default_address_view(request, pk):
    address = get_object_or_404(DeliveryAddress, pk=pk, user=request.user)
    address.is_default = True
    address.save()
    messages.success(request, f'"{address.label}" address set as default.')
    return redirect('accounts:profile')
