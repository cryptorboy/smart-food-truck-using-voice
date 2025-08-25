from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from foodtrucks.models import MenuItem, FoodTruck
from django.contrib import messages
from core.models import Order

@login_required
def manage_menu(request):
    try:
        truck = FoodTruck.objects.get(owner=request.user)
    except FoodTruck.DoesNotExist:
        messages.error(request, "You must register your food truck first.")
        return redirect('dashboard_owner')  # or registration view
    items = MenuItem.objects.filter(food_truck=truck)

    if request.method == 'POST':
            name = request.POST['name']
            description = request.POST['description']
            price = request.POST['price']
            category = request.POST.get('category')
            image = request.FILES.get('image')
            if request.FILES.get("image"):  # 📸 Handle file upload
                image = request.FILES["image"]
            MenuItem.objects.create(    
                food_truck=truck,
                name=name,
                description=description,
                price=price,
                category=category,
                image=image
            )
            messages.success(request, "Item added successfully.")
            return redirect('manage_menu')

    return render(request, 'foodtruck/new_manage_menu.html', {
        'truck': truck,
        'items': items,
    })

@login_required
def owner_menu(request):
    truck = FoodTruck.objects.filter(owner=request.user).first()
    if not truck:
        return redirect('owner_dashboard')

    menu_items = MenuItem.objects.filter(food_truck=truck)
    return render(request, 'foodtruck/menu.html', {
        'truck': truck,
        'menu_items': menu_items
    })

@login_required
def add_menu_item(request):
    truck = FoodTruck.objects.filter(owner=request.user).first()

    if request.method == 'POST':
        name = request.POST['name']
        description = request.POST['description']
        price = request.POST['price']
        category = request.POST.get('category')
        image = request.FILES.get('image')

        MenuItem.objects.create(
            food_truck=truck,
            name=name,
            description=description,
            price=price,
            category=category,
            image=image
        )
        messages.success(request, "Item added successfully.")
        return redirect('manage_menu')

    item = MenuItem()  # Empty object for rendering choices
    return render(request, 'foodtruck/add_menu_item.html', {'item': item})


@login_required
def edit_menu_item(request, item_id):
    try:
        truck = FoodTruck.objects.get(owner=request.user)
    except FoodTruck.DoesNotExist:
        messages.error(request, "You must register your food truck first.")
        return redirect('dashboard_owner')  # or registration view
    items = MenuItem.objects.filter(food_truck=truck)
    item = get_object_or_404(MenuItem, id=item_id)

    if item.food_truck.owner != request.user:
        messages.error(request, "Unauthorized access.")
        return redirect('owner_dashboard')

    if request.method == 'POST':
        item.name = request.POST['name']
        item.description = request.POST['description']
        item.price = request.POST['price']
        item.category = request.POST.get('category')
        if request.FILES.get('image'):
            item.image = request.FILES['image']

        item.save()
        messages.success(request, "Item updated.")
        return redirect('manage_menu')

    return render(request, 'foodtruck/new_manage_menu.html', {
        'item': item,
        'truck': truck,
        'items': items,
        })

@login_required
def delete_menu_item(request, item_id):
    item = get_object_or_404(MenuItem, id=item_id)
    if item.food_truck.owner == request.user:
        item.delete()
        messages.success(request, 'Item deleted.')
    return redirect('manage_menu')

@login_required
def owner_orders(request):
    truck = get_object_or_404(FoodTruck, owner=request.user)
    if request.method == 'POST':
        order_id = request.POST.get('order_id')
        new_status = request.POST.get('new_status')
        order = get_object_or_404(Order, id=order_id, food_truck=truck)
        order.status = new_status
        order.save()
        messages.success(request, f"Order #{order.id} updated.")
        return redirect('owner_orders')

    all_orders = Order.objects.filter(food_truck=truck).select_related('customer').prefetch_related('items__menu_item')

    grouped_orders = {
        'Pending': [],
        'Preparing': [],
        'Out for Delivery': [],
        'Completed': []
    }

    for order in all_orders:
        grouped_orders[order.get_status_display()].append(order)

    return render(request, 'foodtruck/manage_order.html', {
        'grouped_orders': grouped_orders,
    })

@login_required
def update_order_status(request, order_id):
    order = get_object_or_404(Order, id=order_id, food_truck__owner=request.user)
    if order.status == 'pending':
        order.status = 'preparing'
    elif order.status == 'preparing':
        order.status = 'out_for_delivery'
    elif order.status == 'out_for_delivery':
        order.status = 'completed'
    order.save()
    return redirect('owner_orders')

@login_required
def manage_truck(request):
    # Only get the truck owned by the current user
    truck = FoodTruck.objects.filter(owner=request.user).first()

    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description')
        location_name = request.POST.get('location_name')
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        photo = request.FILES.get("image")
        if request.FILES.get("photo"):  # 📸 Handle file upload
            photo = request.FILES["photo"]
        if truck:
            # Update existing truck
            truck.name = name
            truck.description = description
            truck.location_name = location_name
            truck.latitude = latitude
            truck.longitude = longitude
            if photo:   # only replace if new image uploaded
                truck.photo = photo
            truck.save()
            messages.success(request, "Food truck updated.")
        else:
            # Create a new truck
            FoodTruck.objects.create(
                owner=request.user,
                name=name,
                description=description,
                location_name=location_name,
                latitude=latitude,
                longitude=longitude,
                photo = photo,
            )
            messages.success(request, "Food truck registered.")

        return redirect('manage_truck')
# 🟦 Order Status Counts
    order_counts = {
        'pending': 0,
        'preparing': 0,
        'out_for_delivery': 0,
        'completed': 0,
    }

    if truck:
        orders = Order.objects.filter(food_truck=truck)
        for status in order_counts:
            order_counts[status] = orders.filter(status=status).count()

    menu_items = MenuItem.objects.filter(food_truck=truck) if truck else []
    return render(request, 'foodtruck/register_truck.html', {
        'truck': truck,
        'menu_items': menu_items,
        'order_counts': order_counts
    })