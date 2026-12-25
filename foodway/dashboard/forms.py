import os
from django import forms
from django.utils import timezone

from menu.models import FoodCategory, FoodItem, Restaurant
from orders.models import Coupon, Order


ALLOWED_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}


def _validate_image_file(file_obj):
    if not file_obj:
        return file_obj
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise forms.ValidationError('Please upload a valid image file (.jpg, .jpeg, .png, .webp, .gif).')
    if file_obj.size > 5 * 1024 * 1024:
        raise forms.ValidationError('Image file size must be under 5 MB.')
    return file_obj


class BootstrapFormMixin:
    def _style_fields(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = FoodCategory
        fields = ('name', 'slug', 'description', 'icon_class', 'image', 'static_image', 'display_order', 'is_active')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        self._style_fields()

    def clean_image(self):
        return _validate_image_file(self.cleaned_data.get('image'))


class RestaurantForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Restaurant
        fields = (
            'name', 'slug', 'tagline', 'cuisines', 'area', 'rating',
            'delivery_time_mins', 'price_for_two', 'offer_badge',
            'image', 'static_image', 'is_bestseller', 'is_active',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        self._style_fields()

    def clean_image(self):
        return _validate_image_file(self.cleaned_data.get('image'))


class FoodItemForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = FoodItem
        fields = (
            'name', 'slug', 'category', 'restaurant', 'description',
            'price', 'original_price', 'rating', 'review_count', 'prep_time_mins',
            'image', 'static_image', 'is_veg', 'is_bestseller', 'is_trending', 'is_available',
        )
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        self._style_fields()

    def clean_image(self):
        return _validate_image_file(self.cleaned_data.get('image'))

    def clean(self):
        cleaned = super().clean()
        price = cleaned.get('price')
        original = cleaned.get('original_price')
        if price and original and original <= price:
            self.add_error('original_price', 'Original MRP must be greater than the selling price.')
        return cleaned


class CouponForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Coupon
        fields = (
            'code', 'title', 'description', 'discount_type', 'discount_value',
            'min_order_amount', 'max_discount_amount', 'valid_from', 'valid_until',
            'usage_limit', 'per_user_limit', 'is_first_order_only',
            'is_featured_offer', 'is_active',
        )
        widgets = {
            'valid_from': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'valid_until': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'description': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for dt_field in ('valid_from', 'valid_until'):
            self.fields[dt_field].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']
        if not self.instance.pk and not self.initial.get('valid_from'):
            self.initial['valid_from'] = timezone.localtime(timezone.now()).strftime('%Y-%m-%dT%H:%M')
        self._style_fields()

    def clean(self):
        cleaned = super().clean()
        discount_type = cleaned.get('discount_type')
        discount_value = cleaned.get('discount_value')
        valid_from = cleaned.get('valid_from')
        valid_until = cleaned.get('valid_until')

        if discount_type == 'percent' and discount_value and discount_value > 90:
            self.add_error('discount_value', 'Percentage discount cannot exceed 90%.')
        if valid_from and valid_until and valid_until <= valid_from:
            self.add_error('valid_until', 'Expiration date must be after the start date.')
        return cleaned


class OrderStatusForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = ('order_status', 'payment_status')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
