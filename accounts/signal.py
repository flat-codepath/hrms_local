from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from payroll.models import SalaryStructure
from .models import User ,UserProfile # Assuming User is your custom user model

@receiver(post_save, sender=User)
def create_employee_profile(sender, instance=None, created=False, **kwargs):
    if created:
        user_profile, _ = UserProfile.objects.get_or_create(user=instance)
        SalaryStructure.objects.create(employee=user_profile)
