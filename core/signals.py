from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from .models import  Notification
from attendence.models import LeaveRequest
from django.contrib.auth import get_user_model

User = get_user_model()

@receiver(post_save, sender=LeaveRequest)
def create_leave_request_notification(sender, instance, created, **kwargs):
    """
    Automatically sends notifications for leave requests.
    """
    if created:
        # --- Notify all HR Users ---
        hr_users = User.objects.filter(role__in=['hr', 'superadmin'])
        title = "New Leave Request"
        employee_name = instance.employee.user.full_name or instance.employee.user.email
        body = f"{employee_name} requested {instance.total_days} days off."
        
        # We need a URL for the details page
        # We will create this URL in Part 3, named 'leave-detail'
        try:
            link = reverse('leave-detail', args=[str(instance.id)])
        except Exception:
            link = "/dashboard/" # Fallback

        for user in hr_users:
            Notification.objects.create(
                user=user,
                title=title,
                body=body,
                link=link
            )
            
    if not created and instance.status != 'pending':
        # --- Notify the Employee of the decision ---
        title = f"Leave Request {instance.status.title()}" # "Leave Request Approved"
        body = f"Your request for {instance.start_date.strftime('%d %b')} was {instance.status}."
        
        # We will create this URL in Part 3, named 'mark-as-read'
        # The link will just go to the dashboard after marking as read.
        
        notification = Notification.objects.create(
            user=instance.employee.user,
            title=title,
            body=body,
            link=reverse('dashboard') # Just go to the dashboard
        )