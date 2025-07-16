import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from core.models import CartItem, Order, OrderItem
from foodtrucks.models import MenuItem

import cohere
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from foodtrucks.models import FoodTruck
from .models import CartItem, Order
from django.contrib.auth.models import User

# Set your Cohere API key in settings.py
from django.conf import settings
import razorpay
from django.shortcuts import render, redirect, get_object_or_404
from core.models import CartItem
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from foodtrucks.models import FoodTruck, MenuItem
from django.contrib import messages
from .models import CartItem, Order, OrderItem

@login_required
def add_to_cart(request, item_id):
    item = get_object_or_404(MenuItem, id=item_id)

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        menu_item=item  
    )
    if not created:
        cart_item.quantity += 1
    cart_item.save()

    return redirect('view_cart')

@login_required
def view_cart(request):
    cart_items = CartItem.objects.filter(user=request.user)
    total = sum(item.total_price() for item in cart_items)
    return render(request, 'core/cart.html', {
        'cart_items': cart_items,
        'total': total
    })

@login_required
def remove_cart_item(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)
    item.delete()
    return redirect('view_cart')
@login_required
def view_menu(request, truck_id):
    truck = get_object_or_404(FoodTruck, id=truck_id)
    menu_items = MenuItem.objects.filter(food_truck=truck)
    return render(request, 'core/view_menu.html', {
        'truck': truck,
        'menu_items': menu_items,
    })

@login_required
def delete_menu_item(request, item_id):
    item = get_object_or_404(MenuItem, id=item_id)
    if item.food_truck.owner == request.user:
        item.delete()
        messages.success(request, "Item deleted.")
    else:
        messages.error(request, "Unauthorized.")
    return redirect('owner_menu')

@login_required
def place_order(request):
    cart_items = CartItem.objects.filter(user=request.user)
    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('view_cart')

    # Get food truck from first item
    food_truck = cart_items[0].menu_item.food_truck

    total = sum(item.total_price() for item in cart_items)

    # Assume lat/lng from session or hidden field
    customer_lat = request.session.get('customer_lat')
    customer_lng = request.session.get('customer_lng')
    location_label = request.session.get('location_name', '')

    order = Order.objects.create(
        customer=request.user,
        food_truck=food_truck,
        total_amount=total,
        customer_lat=customer_lat,
        customer_lng=customer_lng,
        location_label=location_label
    )

    for item in cart_items:
        OrderItem.objects.create(
            order=order,
            menu_item=item.menu_item,
            quantity=item.quantity,
            price=item.menu_item.price
        )
    cart_items.delete()

    messages.success(request, "Order placed!")
    return redirect('view_orders')


@login_required
def view_orders(request):
    orders = Order.objects.filter(customer=request.user).order_by('-created_at')
    
    # Add coordinates to each order
    order_data = []
    for order in orders:
        order_data.append({
            'id': order.id,
            'status': order.status,
            'created_at': order.created_at,
            'total': order.total_amount,
            'truck_name': order.food_truck.name,
            'truck_lat': order.food_truck.latitude,
            'truck_lng': order.food_truck.longitude,
            'customer_lat': order.customer_lat,
            'customer_lng': order.customer_lng,
            'items': order.items.all()
        })

    return render(request, 'core/orders_map.html', {
        'orders': order_data
    })



from users.models import Profile  # if profile is in users app

@login_required
def checkout_view(request):
    cart_items = CartItem.objects.filter(user=request.user)
    if not cart_items:
        messages.error(request, "Cart is empty.")
        return redirect('view_cart')

    total = sum(item.total_price() for item in cart_items)

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method')
        address = request.POST.get('address')

        food_truck = cart_items.first().menu_item.food_truck
        customer_lat = request.session.get('customer_lat')
        customer_lng = request.session.get('customer_lng')
        location_label = request.session.get('location_name', '')

        # Save to Order
        order = Order.objects.create(
            customer=request.user,
            customer_lat=customer_lat,
            customer_lng=customer_lng,
            location_label=location_label,
            food_truck=food_truck,
            total_amount=total,
            payment_method=payment_method,
            is_paid=(payment_method == 'COD'),
        )

        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                menu_item=item.menu_item,
                quantity=item.quantity,
                price=item.total_price()
            )

        cart_items.delete()

        # Save default address to profile
        if hasattr(request.user, 'profile'):
            request.user.profile.default_address = address
            request.user.profile.save()

        if payment_method == 'COD':
            messages.success(request, "Order placed with Cash on Delivery.")
            return redirect('view_orders')

        # Razorpay order
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        razorpay_order = client.order.create({
            'amount': int(total * 100),
            'currency': 'INR',
            'payment_capture': '1'
        })

        order.razorpay_order_id = razorpay_order['id']
        order.save()

        context = {
            'order': order,
            'cart_items': cart_items,
            'razorpay_order_id': razorpay_order['id'],
            'razorpay_key_id': settings.RAZORPAY_KEY_ID,
            'amount': total,
        }
        return render(request, 'core/online_payment.html', context)

    return render(request, 'core/checkout.html', {
        'cart_items': cart_items,
        'total': total,
        'default_address': request.user.profile.default_address if hasattr(request.user, 'profile') else ''
    })


@csrf_exempt
def payment_success(request):
    # For simplicity: mark latest unpaid online order as paid
    order = Order.objects.filter(customer=request.user, is_paid=False, payment_method='ONLINE').last()
    if order:
        order.is_paid = True
        order.save()
        messages.success(request, "Payment successful and order placed.")
    return redirect('view_orders')




from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import json

@csrf_exempt
def voice_command_handler(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            command = data.get('command', '').lower()

            if 'cart' in command:
                return JsonResponse({'redirect_url': '/core/cart/'})
            elif 'order' in command:
                return JsonResponse({'redirect_url': '/core/orders/'})
            elif 'menu' in command:
                return JsonResponse({'redirect_url': '/core/menu/'})
            elif 'food trucks' in command or 'nearby' in command:
                return JsonResponse({'redirect_url': '/dashboard/customer/'})
            elif 'logout' in command:
                return JsonResponse({'redirect_url': '/logout/'})
            else:
                return JsonResponse({'message': 'Sorry, I did not understand that.'})
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

    return JsonResponse({'error': 'Invalid request method'}, status=405)

