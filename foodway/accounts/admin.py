from django.contrib import admin
from .models import DeliveryAddress, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'default_city', 'updated_at')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'recipient_name', 'city', 'pincode', 'is_default')
    list_filter = ('label', 'city', 'is_default')
    search_fields = ('user__username', 'recipient_name', 'city', 'pincode')
