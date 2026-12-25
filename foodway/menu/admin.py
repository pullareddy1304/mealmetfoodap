from django.contrib import admin
from .models import ContactMessage, FoodCategory, FoodItem, Restaurant


@admin.register(FoodCategory)
class FoodCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ('display_order', 'is_active')


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('name', 'area', 'rating', 'delivery_time_mins', 'is_bestseller', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    list_filter = ('is_bestseller', 'is_active')
    search_fields = ('name', 'cuisines', 'area')


@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'restaurant', 'price', 'rating', 'is_veg', 'is_trending', 'is_available')
    list_filter = ('category', 'is_veg', 'is_trending', 'is_bestseller', 'is_available')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name', 'description')
    list_editable = ('price', 'is_trending', 'is_available')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'is_resolved', 'created_at')
    list_filter = ('is_resolved',)
    search_fields = ('name', 'email', 'subject')
