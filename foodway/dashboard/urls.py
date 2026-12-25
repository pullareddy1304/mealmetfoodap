from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.overview_view, name='overview'),
    path('users/', views.users_list_view, name='users_list'),
    path('categories/', views.categories_list_view, name='categories_list'),
    path('categories/add/', views.category_create_view, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_edit_view, name='category_edit'),
    path('categories/<int:pk>/delete/', views.category_delete_view, name='category_delete'),
    path('foods/', views.foods_list_view, name='foods_list'),
    path('foods/add/', views.food_create_view, name='food_create'),
    path('foods/<int:pk>/edit/', views.food_edit_view, name='food_edit'),
    path('foods/<int:pk>/delete/', views.food_delete_view, name='food_delete'),
    path('restaurants/', views.restaurants_list_view, name='restaurants_list'),
    path('restaurants/add/', views.restaurant_create_view, name='restaurant_create'),
    path('restaurants/<int:pk>/edit/', views.restaurant_edit_view, name='restaurant_edit'),
    path('restaurants/<int:pk>/delete/', views.restaurant_delete_view, name='restaurant_delete'),
    path('orders/', views.orders_list_view, name='orders_list'),
    path('orders/<str:order_id>/', views.order_detail_view, name='order_detail'),
    path('coupons/', views.coupons_list_view, name='coupons_list'),
    path('coupons/add/', views.coupon_create_view, name='coupon_create'),
    path('coupons/<int:pk>/edit/', views.coupon_edit_view, name='coupon_edit'),
    path('coupons/<int:pk>/delete/', views.coupon_delete_view, name='coupon_delete'),
    path('reports/', views.sales_report_view, name='sales_report'),
    path('messages/', views.messages_list_view, name='messages_list'),
    path('messages/<int:pk>/toggle/', views.message_toggle_resolved_view, name='message_toggle'),
]
