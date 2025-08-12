"""
URL configuration for grubgo_project project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path('menu/<int:truck_id>/', views.view_menu, name='view_menu'),
    path('cart/', views.view_cart, name='view_cart'),
    path('cart/add/<int:item_id>/', views.add_to_cart, name='add_to_cart'),
    path('owner/menu/delete/<int:item_id>/', views.delete_menu_item, name='delete_menu_item'),
    path('cart/remove/<int:item_id>/', views.remove_cart_item, name='remove_cart_item'),
    path('cart/update/<int:item_id>/', views.update_cart_item, name='update_cart_item'),
    path('cart/update_cart/<int:item_id>/', views.update_cart, name='update_cart'),
    path('cart/place_order/', views.place_order, name='place_order'),
    path('orders/', views.view_orders, name='view_orders'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('payment/success/', views.payment_success, name='payment_success'),
    # path('api/voice-command/', views.voice_command_handler, name='voice_command'),
    path("api/voice-command/", views.voice_command_view, name="voice_command_api"),
]