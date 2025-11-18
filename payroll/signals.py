from django.db.models.signals import post_save, pre_save
from django.conf import settings
from django.dispatch import receiver
from .models import Payslip
from core.models import Notification
from django.urls import reverse


@receiver(pre_save, sender=Payslip)
def notify_employee_salary_paid(sender, instance, **kwargs):
    if instance.pk: # Ensure it's an update, not a creation
        try:
            old_instance = Payslip.objects.get(pk=instance.pk)
            
            # Check if status changed from something else TO 'Paid'
            if old_instance.status != 'Paid' and instance.status == 'Paid':
                
                month_name = instance.pay_cycle_start.strftime('%B') if instance.pay_cycle_start else "this month"
                
                Notification.objects.create(
                    user=instance.employee.user,
                    title="Salary Credited",
                    body=f"Your payslip for {month_name} {instance.year} is now available.",
                    # We will create this view in Part 4
                    link=reverse('my-payslip-detail', args=[str(instance.id)])
                )
        except Payslip.DoesNotExist:
            pass