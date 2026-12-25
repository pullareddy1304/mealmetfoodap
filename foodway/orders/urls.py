from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('offers/', views.offers_view, name='offers'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:food_id>/', views.add_to_cart_view, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart_item_view, name='update_cart_item'),
    path('cart/remove/<int:item_id>/', views.remove_cart_item_view, name='remove_cart_item'),
    path('coupon/apply/', views.apply_coupon_view, name='apply_coupon'),
    path('coupon/remove/', views.remove_coupon_view, name='remove_coupon'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('pay/<str:order_id>/', views.razorpay_checkout_view, name='razorpay_checkout'),
    path('pay/<str:order_id>/verify/', views.razorpay_verify_view, name='razorpay_verify'),
    path('pay/<str:order_id>/simulate/', views.razorpay_simulate_view, name='razorpay_simulate'),
    path('confirmation/<str:order_id>/', views.order_confirmation_view, name='order_confirmation'),
    path('history/', views.order_history_view, name='order_history'),
    path('order/<str:order_id>/', views.order_detail_view, name='order_detail'),
    path('order/<str:order_id>/cancel/', views.cancel_order_view, name='cancel_order'),
]
