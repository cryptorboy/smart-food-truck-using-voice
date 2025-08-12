import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from core.models import CartItem, Order, OrderItem
from foodtrucks.models import MenuItem
import re
import requests
import cohere
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from foodtrucks.models import FoodTruck
from .models import CartItem, Order
from django.contrib.auth.models import User
from .utils import haversine_distance,get_lat_lng_from_location,extract_intent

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
    truck_id = item.food_truck_id
    # Get quantity from POST
    quantity = int(request.POST.get('quantity', 1))

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        menu_item=item
    )
    if not created:
        cart_item.quantity += quantity
    else:
        cart_item.quantity = quantity

    cart_item.save()
    # return redirect('view_cart')  # or 'view_menu' if needed
    return redirect('view_menu', truck_id)
    

@login_required
def view_cart(request):
    cart_items = CartItem.objects.filter(user=request.user)
    total = sum(item.total_price() for item in cart_items)
    return render(request, 'core/view_cart.html', {
        'cart_items': cart_items,   
        'total': total
    })

@login_required
def remove_cart_item(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)
    item.delete()
    return redirect('view_cart')

@login_required
def update_cart_item(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)
    food_truck = item.menu_item.food_truck_id

    if request.method == 'POST':
        action = request.POST.get('action')  # increment, decrement, or update
        new_quantity = int(request.POST.get('quantity', item.quantity))

        if action == 'increment':
            item.quantity += 1
            item.save()

        elif action == 'decrement':
            if item.quantity > 1:
                item.quantity -= 1
                item.save()
            else:
                item.delete()  # Remove item if it reaches 0

        elif new_quantity > 0:
            item.quantity = new_quantity
            item.save()

        else:
            item.delete()  # Remove if 0 or less
        return redirect('view_menu',food_truck)
    return redirect('view_cart')
    

@login_required
def view_menu(request, truck_id):
    truck = get_object_or_404(FoodTruck, id=truck_id)
    menu_items = MenuItem.objects.filter(food_truck=truck)
    cart_items = CartItem.objects.filter(user=request.user)
    quantities = {ci.menu_item.id: ci.quantity for ci in cart_items}
    total = sum(item.total_price() for item in cart_items)
    categories = (
        MenuItem.objects
        .filter(food_truck=truck)
        .values_list('category', flat=True)
        .distinct()
    )
    for item in menu_items:
        item.quantity = quantities.get(item.id, 0)
    return render(request, 'core/menu.html', {
        'truck': truck,
        'menu_items': menu_items,
        'categories': categories,
        'cart_items': cart_items,
        'total': total,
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

co = cohere.Client(settings.COHERE_API_KEY)

@csrf_exempt

def voice_command_view(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        command = data.get('command')
        parsed = extract_intent(command)

        intent = parsed.get('intent', 'unknown')
        location = parsed.get('location')
        truck_name = parsed.get('truck_name')
        print(parsed)
        items = parsed.get('items', [])  # This is now a list of items

        if intent == 'show_nearby_trucks' and location:
            lat, lng = get_lat_lng_from_location(location)
            if not lat:
                return JsonResponse({'message': f"Couldn't find trucks near {location}."})

            request.session['customer_lat'] = lat
            request.session['customer_lng'] = lng

            trucks = []
            for truck in FoodTruck.objects.all():
                dist = haversine_distance(lat, lng, truck.latitude, truck.longitude)
                if dist <= 5:
                    trucks.append({
                        'id': truck.id,
                        'name': truck.name,
                        'distance': round(dist, 2),
                    })

            if not trucks:
                return JsonResponse({'message': f"No food trucks found near {location}."})
            return JsonResponse({'message': f"Showing trucks near {location}.", 'redirect_url': '/dashboard/customer/'})

        elif intent == 'show_menu_by_name' and truck_name:
            truck = FoodTruck.objects.filter(name__iexact=truck_name).first()
            if not truck:
                return JsonResponse({'message': f"No food truck found with name {truck_name}."})
            return JsonResponse({'message': f"Showing menu for {truck.name}.", 'redirect_url': f'/core/menu/{truck.id}/'})

        elif intent == 'add_to_cart' and items:
            errors = []
            for entry in items:
                item_name = entry.get('name')
                quantity = entry.get('quantity', 1)

                menu_item = MenuItem.objects.filter(name__icontains=item_name).first()
                if not menu_item:
                    errors.append(item_name)
                    continue

                cart_item, created = CartItem.objects.get_or_create(user=request.user, menu_item=menu_item)
                if not created:
                    cart_item.quantity += quantity
                else:
                    cart_item.quantity = quantity
                cart_item.save()

            if errors:
                return JsonResponse({'message': f"Some items not found: {', '.join(errors)}."})
            return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})
            return JsonResponse({'message': "Items added to your cart."})


        elif intent == 'remove_from_cart' and items:
            errors = []
            for entry in items:
                item_name = entry.get('name')
                menu_item = MenuItem.objects.filter(name__icontains=item_name).first()
                if menu_item:
                    CartItem.objects.filter(user=request.user, menu_item=menu_item).delete()
                else:
                    errors.append(item_name)

            if errors:
                return JsonResponse({'message': f"Some items not found in cart: {', '.join(errors)}."})
            return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})
            return JsonResponse({'message': "Items removed from your cart."})
        
        elif intent == 'decrease_cart_quantity' and items:
            messages = []
            for entry in items:
                item_name = entry.get('name')
                quantity = entry.get('quantity', 1)

                menu_item = MenuItem.objects.filter(name__icontains=item_name).first()
                if not menu_item:
                    messages.append(f"No item named {item_name} found.")
                    continue

                cart_item = CartItem.objects.filter(user=request.user, menu_item=menu_item).first()
                if not cart_item:
                    messages.append(f"{item_name} not found in your cart.")
                    continue

                if cart_item.quantity <= quantity:
                    cart_item.delete()
                    messages.append(f"Removed all {item_name}(s) from your cart.")
                    return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})
                else:
                    cart_item.quantity -= quantity
                    cart_item.save()
                    messages.append(f"Decreased {item_name} quantity by {quantity}.")
                    return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})

            return JsonResponse({'message': " ".join(messages)})



        elif intent == 'update_cart' and items:
            errors = []
            for entry in items:
                item_name = entry.get('name')
                quantity = entry.get('quantity', 1)
                menu_item = MenuItem.objects.filter(name__icontains=item_name).first()
                if not menu_item:
                    errors.append(item_name)
                    continue

                cart_item = CartItem.objects.filter(user=request.user, menu_item=menu_item).first()
                if cart_item:
                    cart_item.quantity = quantity
                    cart_item.save()
                    return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})
                else:
                    errors.append(item_name)

            if errors:
                return JsonResponse({'message': f"Some items not found in cart: {', '.join(errors)}."})
            return JsonResponse({'message': "Cart updated successfully."})

        elif intent == 'view_cart':
            return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/cart/'})

        
        elif intent == 'checkout_cart':
            payment_method = parsed.get('payment_method')
            print(payment_method)
            cart_items = CartItem.objects.filter(user=request.user)
            total = sum(item.total_price() for item in cart_items)

            if not cart_items.exists():
                return JsonResponse({'message': 'Your cart is empty.'})

            # If payment method is included, place the order directly
            if payment_method:
                order = Order.objects.create(
                    customer=request.user,
                    status='Placed',
                    payment_method=payment_method,
                    total_amount=total
                )
                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        item=item.item,
                        quantity=item.quantity
                    )
                cart_items.delete()
                return JsonResponse({'message': f"Order placed with {payment_method}.", 'redirect_url': '/core/order-tracking/'})

        return JsonResponse({'message': "Here is your cart.", 'redirect_url': '/core/checkout/'})


    return JsonResponse({'message': "Invalid request."})


def update_cart(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)
    food_truck = item.menu_item.food_truck_id

    if request.method == 'POST':
        action = request.POST.get('action')  # increment, decrement, or update
        new_quantity = int(request.POST.get('quantity', item.quantity))

        if action == 'increment':
            item.quantity += 1
            item.save()

        elif action == 'decrement':
            if item.quantity > 1:
                item.quantity -= 1
                item.save()
            else:
                item.delete()  # Remove item if it reaches 0

        elif new_quantity > 0:
            item.quantity = new_quantity
            item.save()

        else:
            item.delete()  # Remove if 0 or less
    return redirect('view_cart')