from django.contrib import messages 
from django.shortcuts import redirect

# --- 1. ADD THIS HELPER FUNCTION ---
def get_client_ip(request):
    """Gets the real IP address from a request."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    print(ip)
    return ip



def hr_required(function):
    def wrap(request, *args, **kwargs):
        if request.user.role in ['hr', 'superadmin']:
            return function(request, *args, **kwargs)
        else:
            messages.error(request, "You do not have permission to access this page.")
            return redirect('dashboard')
    return wrap