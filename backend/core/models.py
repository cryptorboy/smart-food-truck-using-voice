from django.db import models
from django.contrib.auth.models import User
from foodtrucks.models import MenuItem, FoodTruck

class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=0)

    def total_price(self):
        return self.quantity * self.menu_item.price

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'pending'),
        ('preparing', 'preparing'),
        ('out_for_delivery', 'out for delivery'),
        ('completed', 'completed'),
    ]
    PAYMENT_CHOICES = [
        ('COD', 'Cash on Delivery'),
        ('ONLINE', 'Online Payment'),
    ]
    payment_method = models.CharField(max_length=10, choices=PAYMENT_CHOICES, default='COD')
    is_paid = models.BooleanField(default=False)


    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    customer_lat = models.FloatField(null=True, blank=True)
    customer_lng = models.FloatField(null=True, blank=True)
    location_label = models.CharField(max_length=100, blank=True)

    food_truck = models.ForeignKey(FoodTruck, on_delete=models.CASCADE, related_name='truck_orders')
    total_amount = models.DecimalField(max_digits=8, decimal_places=2,default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    def __str__(self):
        return f"Order #{self.pk} - {self.customer.username} - {self.status}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=6, decimal_places=2,default=0)
    def total_price(self):
        return self.quantity * self.menu_item.price
