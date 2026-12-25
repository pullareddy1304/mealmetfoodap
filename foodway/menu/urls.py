from django.urls import path
from . import views

app_name = 'menu'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('menu/', views.menu_view, name='menu'),
    path('food/<slug:slug>/', views.food_detail_view, name='food_detail'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
]
