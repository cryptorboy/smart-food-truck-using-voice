import math
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import cohere
from math import radians, cos, sin, asin, sqrt
import json
from django.conf import settings
from .models import FoodTruck

def haversine_distance(lat1, lon1, lat2, lon2):
    # Convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    # Haversine formula
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    km = 6371 * c
    return km


def get_lat_lng_from_location(location_name):
    print(location_name)
    url = f"https://nominatim.openstreetmap.org/search?q={location_name}&format=json"
    try:
        response = requests.get(url, headers={'User-Agent': 'GrubGoApp/1.0'})
        data = response.json()
        print(float(data[0]['lat']), float(data[0]['lon']))
        if data:
            return float(data[0]['lat']), float(data[0]['lon'])
    except:
        pass
    return None, None

import re
import requests

COHERE_API_KEY = settings.COHERE_API_KEY

# def extract_intent(command):
#     endpoint = "https://api.cohere.ai/v1/chat"

#     headers = {
#         "Authorization": f"Bearer {settings.COHERE_API_KEY.strip()}",
#         "Content-Type": "application/json"
#     }

#     # Better system prompt for Chat endpoint
#     chat_prompt = f"""
# You are a smart assistant for a food truck app. Extract the intent and relevant fields from the user's voice command.

# Supported intents:
# - show_nearby_trucks (requires location)
# - show_menu_by_name (requires truck name)
# - add_to_cart (requires item and quantity)
# - track_order
# - checkout_cart
# - cancel_order
# - unknown

# If the intent is `add_to_cart`, return all items mentioned with their quantity.

# Always reply using this exact format:

# Intent: add_to_cart
# Items:
# - name: samosa
#   quantity: 2
# - name: large chicken burger
#   quantity: 1

# Or, if only one item:
# Intent: add_to_cart
# Items:
# - name: samosa
#   quantity: 1

# Other example:
# Intent: show_nearby_trucks
# Location: Shivaji Nagar

# User: "{command}"
# """


#     data = {
#         "model": "command-r",
#         "message": chat_prompt,
#         "temperature": 0.3,
#         "max_tokens": 200
#     }

#     try:
#         response = requests.post(endpoint, headers=headers, json=data)
#         response.raise_for_status()
#         result = response.json().get("text") or response.json().get("response", "")
#         print("Cohere raw output:", result)
#     except requests.exceptions.RequestException as e:
#         print("Cohere API Error:", e)
#         return {'intent': 'unknown'}

#     # Extract fields from raw output
#     intent = re.search(r'Intent:\s*(\w+)', result)
#     location = re.search(r'Location:\s*(.+)', result)
#     truck = re.search(r'TruckName:\s*(.+)', result)
#     item = re.search(r'Item:\s*(.+)', result)
#     qty = re.search(r'Quantity:\s*(\d+)', result)

#     parsed = {
#         'intent': intent.group(1) if intent else 'unknown',
#         'location': location.group(1).strip() if location else None,
#         'truck_name': None,
#         'items': [],
#     }

#     if truck:
#         name = truck.group(1).strip()
#         match = FoodTruck.objects.filter(name__icontains=name).first()
#         if match:
#             parsed['truck_name'] = match.name

#     # Parse multiple items if present
#     item_lines = re.findall(r'-\s*name:\s*(.+?)\s*quantity:\s*(\d+)', result, re.IGNORECASE)
#     for item_name, qty in item_lines:
#         parsed['items'].append({
#             'name': item_name.strip(),
#             'quantity': int(qty)
#         })

#     # Backward compatibility for single item
#     if not parsed['items'] and item:
#         parsed['items'].append({
#             'name': item.group(1).strip(),
#             'quantity': int(qty.group(1)) if qty else 1
#         })


#     return parsed

def extract_intent(command):
    endpoint = "https://api.cohere.ai/v1/chat"

    headers = {
        "Authorization": f"Bearer {settings.COHERE_API_KEY.strip()}",
        "Content-Type": "application/json"
    }

    # Better system prompt for Chat endpoint
    chat_prompt = f"""
You are a smart assistant for a food truck app. Your job is to extract the user's **intent** and the required fields (like location, truck name, item, quantity, etc.) from their voice command.
You are a smart assistant for a food truck ordering app. The user may be ready to place an order. Extract whether they want to **checkout their cart**.
Here are the supported intents:
- show_nearby_trucks (requires location)
- show_menu_by_name (requires truck name)
- add_to_cart (requires one or more items and their quantities)
- remove_from_cart (requires only item name)
- decrease_cart_quantity (requires item name and quantity to reduce)
- update_cart (requires item and new quantity)
- view_cart
- track_order
- checkout_cart
- cancel_order
- unknown (when nothing matches)

⚠️ Important Rules:
- If the command says “remove 1 samosa” → intent is `decrease_cart_quantity`
- If it says “remove samosa” → treat as `decrease_cart_quantity` with quantity 1
- If it says “delete samosa” or “remove samosa completely” → intent is remove_from_cart
- Always extract **all items and quantities** correctly if multiple items are mentioned
- Use singular form for items if needed (e.g., “burgers” → “burger”)

Supported intents:
- checkout_cart (optionally accepts payment_method: cash, upi, card)

Some example commands that mean checkout_cart:
- "I want to place my order"
- "Proceed to checkout"
- "I'm ready to order"
- "Go to payment"
- "Checkout now"
- "Place the order"

If the user says anything related to checking out, paying, or placing an order, the intent is checkout_cart.
---

### Output Format (Text Only)

If multiple items:
Intent: add_to_cart  
Items:  
- name: samosa  
  quantity: 2  
- name: burger  
  quantity: 1  

If single item:
Intent: update_cart  
Item: burger  
Quantity: 3  

If showing a truck menu:
Intent: show_menu_by_name  
TruckName: Tasty Bites  

If nearby search:
Intent: show_nearby_trucks  
Location: MG Road  

If tracking, cart, etc.:
Intent: view_cart  

---

User Command: "{command}"

"""

    data = {
        "model": "command-r",
        "message": chat_prompt,
        "temperature": 0.3,
        "max_tokens": 200
    }

    try:
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        result = response.json().get("text") or response.json().get("response", "")
        print("Cohere raw output:", result)
    except requests.exceptions.RequestException as e:
        print("Cohere API Error:", e)
        return {'intent': 'unknown'}

    # Extract fields from raw output
    intent = re.search(r'Intent:\s*(\w+)', result)
    location = re.search(r'Location:\s*(.+)', result)
    truck = re.search(r'TruckName:\s*(.+)', result)
    item = re.search(r'Item:\s*(.+)', result)
    qty = re.search(r'Quantity:\s*(\d+)', result)
    payment = re.search(r'Payment Method:\s*(.+)', result)


    parsed = {
        'intent': intent.group(1) if intent else 'unknown',
        'location': location.group(1).strip() if location else None,
        'truck_name': None,
        'items': [],
        'payment_method': payment.group(1).strip().lower() if payment else None,
    }

    # Try to match truck name from DB
    if truck:
        name = truck.group(1).strip()
        match = FoodTruck.objects.filter(name__icontains=name).first()
        if match:
            parsed['truck_name'] = match.name

    item_lines = re.findall(r'-\s*name:\s*(.+?)\s*quantity:\s*(\d+)', result, re.IGNORECASE)
    for item_name, qty in item_lines:
        parsed['items'].append({
            'name': item_name.strip(),
            'quantity': int(qty)
        })

    # Backward compatibility for single item
    if not parsed['items'] and item:
        parsed['items'].append({
            'name': item.group(1).strip(),
            'quantity': int(qty.group(1)) if qty else 1
        })

    return parsed
if __name__ == '__main__':
    cmd = "Show me the menu of Rajdhani Express"
    parsed = extract_intent(cmd)
    print(parsed)