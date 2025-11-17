from .models import Notification
from datetime import datetime

def unread_notifications(request):
    if request.user.is_authenticated:
         now = datetime.now()
         notifications=Notification.objects.filter(user=request.user,  is_read=False)
         return {
              'unread_notifications': notifications,
              'unread_count': notifications.count(),
               'full_name': request.user.full_name or request.user.email,
               'current_date': now.strftime('%A, %d-%m-%Y'),
               'greeting': "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening",
               'current_month': datetime.now().month, # New
               'current_year': datetime.now().year,    # New
               'profile':request.user.userprofile
         }
    return {}