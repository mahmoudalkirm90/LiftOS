from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

class SubscriptionPlan(models.Model):

    name = models.CharField(max_length=100 , unique=True)
    duration_days= models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=10 , decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "subscription_plans"
        ordering = ["-id"]

    def __str__(self) :
        return f"{self.name} - {self.duration_days} days - ${self.price}"
