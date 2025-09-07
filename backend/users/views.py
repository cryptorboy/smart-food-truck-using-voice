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
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404

load_dotenv()

@csrf_protect
def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        user_type = request.POST.get('user_type', '')

        # ✅ Basic validations
        if not all([username, email, password, confirm_password, user_type]):
            messages.error(request, "All fields are required.", extra_tags='register')
            return redirect('register')

        if password != confirm_password:
            messages.error(request, "Passwords do not match.", extra_tags='register')
            return redirect('register')

        if len(password) < 6:
            messages.error(request, "Password must be at least 6 characters long.", extra_tags='register')
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.", extra_tags='register')
            return redirect('register')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.", extra_tags='register')
            return redirect('register')

        try:
            # ✅ Create user and profile atomically
            with transaction.atomic():
                user = User.objects.create_user(username=username, email=email, password=password)
                UserProfile.objects.create(user=user, user_type=user_type)

            messages.success(request, "Registration successful! Please log in.", extra_tags='register')
            return redirect('login')

        except Exception as e:
            messages.error(request, f"An error occurred: {str(e)}", extra_tags='register')
            return redirect('register')

    return render(request, 'register.html')


@csrf_protect
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        if not username or not password:
            messages.error(request, "Username and password are required.", extra_tags='login')
            return redirect('login')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            if user.is_active:
                login(request, user)

                # ✅ Check user_type safely
                user_type = getattr(getattr(user, 'userprofile', None), 'user_type', None)
                if user_type == 'customer':
                    return redirect('dashboard_customer')
                elif user_type == 'owner':
                    return redirect('owner_dashboard')
                else:
                    return redirect('home')  # fallback if user_type missing
            else:
                messages.error(request, "Your account is disabled.", extra_tags='login')
        else:
            messages.error(request, "Invalid username or password.", extra_tags='login')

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
    active_order = orders.filter(status__in=['pending', 'preparing', 'out_for_delivery']).first()

    # Get recent delivered orders for history
    past_orders = orders.filter(status='Completed')[:5]  # limit for dashboard
    print(past_orders)
    context = {
        'active_order': active_order,
        'past_orders': past_orders,
        'has_more_orders': orders.filter(status='Completed').count() > 3
    }
    return render(request, 'new_customer_dash.html', context)
    # return render(request, 'new_customer_dash.html')

from core.utils import get_lat_lng_from_location
from foodtrucks.models import FoodTruck
from django.db.models import Sum

@login_required
def owner_dashboard(request):
    # Get logged-in owner’s food truck
    truck = FoodTruck.objects.filter(owner=request.user).first()
    if not truck:
        return render(request, "owner_dashboard.html", {"error": "No truck registered yet!"})

    # Active orders
    active_orders = (
        Order.objects.filter(food_truck=truck.id, status__in=["preparing", "out for delivery"])
    )
    pending_orders = (
        Order.objects.filter(food_truck_id=truck.id, status__in=["pending"])
    )
    print(Order.objects.filter(food_truck=truck.id, status__in=["preparing", "out for delivery"]))

    today = now().date()
    total_earnings = (
        Order.objects.filter(
            food_truck=truck,
            status="completed",
            created_at__date=today
        )
        .aggregate(Sum("total_amount"))
        .get("total_amount__sum", 0)
    ) or 0

    context = {
        "truck": truck,
        "active_orders": active_orders,
        "total_earnings": total_earnings,
        "pending_order": pending_orders.count(),
        "active_order_count": active_orders.count(),
    }
    return render(request, "new_owner_dashboard.html", context)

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