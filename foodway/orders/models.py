from decimal import Decimal
import uuid

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from menu.models import FoodItem


class Coupon(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('flat', 'Flat Amount (₹)'),
        ('percent', 'Percentage (%)'),
    ]

    code = models.CharField(max_length=30, unique=True, help_text='Automatically converted to UPPERCASE.')
    title = models.CharField(max_length=120, help_text='Short attractive headline shown on Offers page.')
    description = models.CharField(max_length=280, blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default='flat')
    discount_value = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    min_order_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    max_discount_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Optional cap on maximum discount (especially for percentage coupons).',
    )
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Leave blank for unlimited global uses.',
    )
    per_user_limit = models.PositiveIntegerField(
        default=1,
        help_text='Set to 1 for one-time coupon usage per customer.',
    )
    is_first_order_only = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_featured_offer = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured_offer', 'min_order_amount', 'code']

    def __str__(self):
        return f"{self.code} ({self.short_benefit})"

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return timezone.now() > self.valid_until

    @property
    def is_currently_valid(self):
        now = timezone.now()
        return self.is_active and self.valid_from <= now <= self.valid_until

    @property
    def total_used(self):
        return self.usages.count()

    @property
    def short_benefit(self):
        if self.discount_type == 'flat':
            return f"₹{int(self.discount_value) if self.discount_value == int(self.discount_value) else self.discount_value} OFF"
        label = f"{int(self.discount_value) if self.discount_value == int(self.discount_value) else self.discount_value}% OFF"
        if self.max_discount_amount:
            cap = int(self.max_discount_amount) if self.max_discount_amount == int(self.max_discount_amount) else self.max_discount_amount
            return f"{label} (up to ₹{cap})"
        return label

    def compute_discount(self, subtotal: Decimal) -> Decimal:
        subtotal = Decimal(subtotal)
        if self.discount_type == 'flat':
            discount = self.discount_value
        else:
            discount = (subtotal * self.discount_value / Decimal('100')).quantize(Decimal('0.01'))
            if self.max_discount_amount is not None:
                discount = min(discount, self.max_discount_amount)
        # Never allow discount to exceed subtotal
        return min(discount, subtotal).quantize(Decimal('0.01'))


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    applied_coupon = models.ForeignKey(
        Coupon,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='active_carts',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart of {self.user.username}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    food_item = models.ForeignKey(FoodItem, on_delete=models.CASCADE, related_name='cart_items')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('cart', 'food_item')
        ordering = ['added_at']

    def __str__(self):
        return f"{self.food_item.name} × {self.quantity}"

    @property
    def line_total(self) -> Decimal:
        return (self.food_item.price * self.quantity).quantize(Decimal('0.01'))


class Order(models.Model):
    ORDER_STATUS_CHOICES = [
        ('placed', 'Order Placed'),
        ('confirmed', 'Confirmed'),
        ('preparing', 'Preparing'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('cod', 'Cash on Delivery'),
        ('razorpay', 'Razorpay (Test Mode)'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]

    CANCELLABLE_STATUSES = {'placed', 'confirmed'}

    order_id = models.CharField(max_length=30, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')

    # Customer & Delivery snapshot
    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    address_line = models.TextField(max_length=300)
    landmark = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)
    delivery_notes = models.CharField(max_length=250, blank=True)

    # Financials (computed strictly on server)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    final_amount = models.DecimalField(max_digits=10, decimal_places=2)

    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    coupon_code_snapshot = models.CharField(max_length=30, blank=True)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='cod')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    order_status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='placed')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order_id} — {self.user.username} (₹{self.final_amount})"

    def save(self, *args, **kwargs):
        if not self.order_id:
            date_part = timezone.now().strftime('%Y%m%d')
            rand_part = uuid.uuid4().hex[:5].upper()
            self.order_id = f"MM-{date_part}-{rand_part}"
        super().save(*args, **kwargs)

    @property
    def can_cancel(self) -> bool:
        return self.order_status in self.CANCELLABLE_STATUSES

    @property
    def status_step_index(self) -> int:
        order_flow = ['placed', 'confirmed', 'preparing', 'out_for_delivery', 'delivered']
        if self.order_status in order_flow:
            return order_flow.index(self.order_status)
        return -1

    @property
    def status_progress_percent(self) -> int:
        idx = self.status_step_index
        if idx < 0:
            return 0
        return int((idx / 4) * 100)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    food_item = models.ForeignKey(FoodItem, on_delete=models.SET_NULL, null=True, blank=True)
    item_name = models.CharField(max_length=140)
    item_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.item_name} × {self.quantity} ({self.order.order_id})"


class CouponUsage(models.Model):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='usages')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='coupon_usages')
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='coupon_usage')
    discount_amount = models.DecimalField(max_digits=8, decimal_places=2)
    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-used_at']

    def __str__(self):
        return f"{self.user.username} used {self.coupon.code} on {self.order.order_id}"


class Payment(models.Model):
    GATEWAY_CHOICES = [
        ('cod', 'Cash on Delivery'),
        ('razorpay', 'Razorpay Test Mode'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    ]

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    gateway = models.CharField(max_length=20, choices=GATEWAY_CHOICES)
    gateway_order_id = models.CharField(max_length=120, blank=True)
    gateway_payment_id = models.CharField(max_length=120, blank=True)
    gateway_signature = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='INR')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    is_test_mode = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment {self.gateway} for {self.order.order_id} ({self.status})"
