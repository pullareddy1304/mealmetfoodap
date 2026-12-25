from django.contrib import admin
from .models import Cart, CartItem, Coupon, CouponUsage, Order, OrderItem, Payment


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'discount_type', 'discount_value', 'min_order_amount', 'valid_until', 'is_first_order_only', 'is_active')
    list_filter = ('discount_type', 'is_first_order_only', 'is_active')
    search_fields = ('code', 'title')
    list_editable = ('is_active',)


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = ('coupon', 'user', 'order', 'discount_amount', 'used_at')
    search_fields = ('coupon__code', 'user__username', 'order__order_id')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('item_name', 'item_price', 'quantity', 'line_total')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'user', 'final_amount', 'discount_amount', 'coupon_code_snapshot', 'payment_method', 'payment_status', 'order_status', 'created_at')
    list_filter = ('order_status', 'payment_method', 'payment_status')
    search_fields = ('order_id', 'user__username', 'full_name', 'phone')
    inlines = [OrderItemInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'gateway', 'amount', 'status', 'is_test_mode', 'created_at')
    list_filter = ('gateway', 'status', 'is_test_mode')


admin.site.register(Cart)
admin.site.register(CartItem)
