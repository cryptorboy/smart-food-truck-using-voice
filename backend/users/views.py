import cohere
import os
from dotenv import load_dotenv
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from .models import UserProfile
from django.contrib import messages
from core.utils import get_lat_lng_from_location, haversine_distance
from foodtrucks.models import FoodTruck,MenuItem
from core.models import Order
from .models import Contact

load_dotenv()

def register_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        confirm_password = request.POST['confirm_password']
        user_type = request.POST['user_type']

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return redirect('register')

        user = User.objects.create_user(username=username, email=email, password=password)
        user.userprofile.user_type = user_type
        user.userprofile.save()
        messages.success(request, "Registration successful! Please log in.")
        return redirect('login')

    return render(request, 'register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(username=username, password=password)
        if user:
            login(request, user)
            user_type = user.userprofile.user_type
            if user_type == 'customer':
                return redirect('dashboard_customer')
            else:
                return redirect('owner_dashboard')
        else:
            messages.error(request, "Invalid credentials.")
            return redirect('login')

    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    return redirect('login')

# Create your views here.
def landing_page(request):
    return render(request, 'landing.html')


@login_required
def customer_dashboard(request):
    orders = Order.objects.filter(customer=request.user).order_by('-created_at')

    # Get first active order
    active_order = orders.filter(status__in=['pending', 'preparing', 'on_the_way']).first()

    # Get recent delivered orders for history
    past_orders = orders.filter(status='completed')[:5]  # limit for dashboard

    context = {
        'active_order': active_order,
        'past_orders': past_orders,
        'has_more_orders': orders.filter(status='completed').count() > 3
    }
    return render(request, 'new_customer_dash.html', context)
    # return render(request, 'new_customer_dash.html')

from core.utils import get_lat_lng_from_location
from foodtrucks.models import FoodTruck


@login_required
def owner_dashboard(request):
    # Only get the truck owned by the current user
    truck = FoodTruck.objects.filter(owner=request.user).first()

    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description')
        location_name = request.POST.get('location_name')
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        if request.FILES.get("photo"):  # 📸 Handle file upload
            photo = request.FILES["photo"]
        if truck:
            # Update existing truck
            truck.name = name
            truck.description = description
            truck.location_name = location_name
            truck.latitude = latitude
            truck.longitude = longitude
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

        return redirect('owner_dashboard')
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
    return render(request, 'owner_dashboard.html', {
        'truck': truck,
        'menu_items': menu_items,
        'order_counts': order_counts
    })

def nearby_truck_view(request):
    trucks = []
    user_lat = user_lng = None

    # Voice-triggered coordinates via GET
    if request.GET.get('lat') and request.GET.get('lng'):
        try:
            user_lat = float(request.GET.get('lat'))
            user_lng = float(request.GET.get('lng'))
            location_name = request.POST.get('location_name')
            request.session['location_name'] = location_name

            request.session['customer_lat'] = user_lat
            request.session['customer_lng'] = user_lng
        except:
            messages.error(request, "Invalid coordinates in request.")
    
    # Manual location input via POST
    elif request.method == 'POST':
        if request.POST.get('latitude') and request.POST.get('longitude'):
            try:
                user_lat = float(request.POST.get('latitude'))
                user_lng = float(request.POST.get('longitude'))
                location_name = request.POST.get('location_name')
                request.session['location_name'] = location_name

                request.session['customer_lat'] = user_lat
                request.session['customer_lng'] = user_lng

            except:
                messages.error(request, "Invalid coordinates received.")
        elif request.POST.get('location_name'):
            location_name = request.POST.get('location_name')
            request.session['location_name'] = location_name
            user_lat, user_lng = get_lat_lng_from_location(location_name)


            if user_lat:
                request.session['customer_lat'] = user_lat
                request.session['customer_lng'] = user_lng
                request.session['location_name'] = location_name

            else:
                messages.error(request, "Could not find that location.")

    # Use session fallback if needed
    if not user_lat or not user_lng:
        user_lat = request.session.get('customer_lat')
        user_lng = request.session.get('customer_lng')
        location_name = request.POST.get('location_name')
        request.session['location_name'] = location_name

        
    if user_lat and user_lng:
        for truck in FoodTruck.objects.all():
            distance = haversine_distance(user_lat, user_lng, truck.latitude, truck.longitude)
            if distance <= 10:
                trucks.append({
                    'id': truck.id,
                    'name': truck.name,
                    'description': truck.description,
                    'lat': truck.latitude,
                    'lng': truck.longitude,
                    'photo' : truck.photo.url,
                    'distance': round(distance, 2)
                })
        trucks.sort(key=lambda t: t['distance'])
    # return render(request, 'core/nearby_truck.html')
    print(request.session.get('location_name'))

    return render(request, 'core/nearby_truck.html', {
        'trucks': trucks,
        'user_lat': user_lat,
        'user_lng': user_lng,
        'location_name': request.session.get('location_name','')
    })

def about_view(request):
    return render(request, 'about.html')

def how_it_works_view(request):
    return render(request, 'how_it_works.html')

def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        message = request.POST.get('message')

        # Save to database
        Contact.objects.create(name=name, email=email, message=message)

        return render(request, 'contact.html', {'success': True})

    return render(request, 'contact.html')
co = cohere.Client(os.getenv("COHERE_API_KEY"))

@csrf_exempt
def parse_voice_location(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            transcript = data.get('transcript', '')

            # Ask Cohere to extract location
            response = co.generate(
                model='command',
                prompt=f"Extract only the location name from this sentence: '{transcript}'. Respond with only the location.",
                max_tokens=20,
                temperature=0.2,
            )

            location = response.generations[0].text.strip()
            return JsonResponse({'location': location})

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)