from django.shortcuts import render,redirect,get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.utils import timezone
from datetime import datetime,date


from accounts.models import  UserProfile
from core.models import OfficeIP,Notification
from .models import Attendance,LeaveRequest
from core.utils import get_client_ip


# Create your views here.
@login_required
@require_http_methods(['POST'])
def add_attendance(request):
    """
    Handles the 'Confirm' click from either the Check-In or Check-Out modal.
    The frontend modal is responsible for the user-facing warning.
    This view performs the final, secure server-side check.
    """
    now = timezone.now()
    today = date.today()
   
    try:
        profile = UserProfile.objects.get(user=request.user)
        user_ip = get_client_ip(request)
        is_office_ip = OfficeIP.objects.filter(ip_address=user_ip).exists()
        department=profile.department
        
        
        start_time=datetime.combine(today, department.start_time)
        print(start_time)
        end_time=datetime.combine(today,department.end_time)
        print(end_time)
        half_day_cutoff = datetime.combine(today, department.half_day_cutoff)
        print(half_day_cutoff)
        grace_period =department.late_grace_period
        print(start_time+grace_period)
        current = datetime.now()
        print(current)
        

        # Check if this is a check-in or check-out action
        action = request.POST.get('action')
        
        if action == 'check-in':
            # --- HANDLE CHECK-IN ---
            
            # Double-check that they haven't already checked in
            if Attendance.objects.filter(employee=profile, date=today).exists():
                messages.info(request, "You have already checked in today.")
                return redirect("dashboard")

            work_mode = request.POST.get('work_mode_choice', 'office') # 'office' or 'wfh'
            
            if work_mode == 'office' and not is_office_ip:
                messages.error(request, "Office check-in failed: You are not on the office network.")
                return redirect("dashboard")
            
            if work_mode == 'wfh':
                if not profile.is_wfh_allowed:
                    # FINAL SERVER-SIDE CHECK
                    messages.error(request, "Your attendance was not marked. You are not authorized for Work From Home.")
                    return redirect("dashboard")
                # If WFH is allowed and they are not on office IP, set mode to 'wfh'
                elif not is_office_ip:
                    work_mode = 'wfh'
            

            if current <= start_time:
                status = "present"
            elif start_time < current <= start_time + grace_period:
                status = "late"
            elif start_time + grace_period < current <= half_day_cutoff:
                status = "half_day"
            else: 
                 messages.error(request, f"Checked-In successfully at  ({work_mode.upper()}).")
                 return redirect('dashboard')
                
            # All checks passed, create the record
            Attendance.objects.create(
                employee=profile,
                date=today,
                check_in_time=now,
                status= status,
                work_mode=work_mode,
                ip_address=user_ip
            )
            messages.success(request, f"Checked-In successfully at {now.strftime('%-I:%M %p')} ({work_mode.upper()}).")

        elif action == 'check-out':
            # --- HANDLE CHECK-OUT ---
            try:
                record = Attendance.objects.get(employee=profile, date=today)
                if record.check_out_time:
                    messages.info(request, "You have already checked out today.")
                else:
                    record.check_out_time = now
                    # You could add logic here to check IP again if required
                    # For example: record.notes = "Checked out from non-office IP"
                    record.save()
                    messages.success(request, f"Checked-Out successfully at {now.strftime('%-I:%M %p')}.")
            except Attendance.DoesNotExist:
                messages.error(request, "Cannot check-out: No check-in record found for today.")

    except UserProfile.DoesNotExist:
        messages.error(request, "Your employee profile could not be found. Please contact HR.")
    except Exception as e:
        messages.error(request, f"An unexpected error occurred: {e}")
        
    return redirect("dashboard")


# --- A decorator to check for HR role ---
def hr_required(function):
    def wrap(request, *args, **kwargs):
        if request.user.role in ['hr', 'superadmin']:
            return function(request, *args, **kwargs)
        else:
            messages.error(request, "You do not have permission to access this page.")
            return redirect('dashboard')
    return wrap



@login_required
@hr_required
def leave_request_detail(request, pk):
    leave = get_object_or_404(LeaveRequest, id=pk)
    context = {'leave': leave}
    # TODO: You should create a template for this
    # return render(request, 'dashboards/leave_detail.html', context)
    
    # For now, just show a simple approval (we'll use this view later)
    # This is a temporary line, replace with a real template
    return redirect('dashboard') 

@login_required
@hr_required
@require_http_methods(['POST']) # Ensure this can only be POSTed to
def approve_leave(request, pk):
    leave = get_object_or_404(LeaveRequest, id=pk, status='pending')
    leave.status = 'approved'
    leave.approved_by = request.user
    leave.save() # This will trigger the signal to notify the employee
    messages.success(request, f"Leave for {leave.employee.user.email} approved.")
    return redirect('dashboard')

@login_required
@hr_required
@require_http_methods(['POST'])
def reject_leave(request, pk):
    leave = get_object_or_404(LeaveRequest, id=pk, status='pending')
    leave.status = 'rejected'
    leave.save() # This will trigger the signal to notify the employee
    messages.success(request, f"Leave for {leave.employee.user.email} rejected.")
    return redirect('dashboard')

@login_required
def mark_notification_as_read(request, pk):
    notification = get_object_or_404(Notification, id=pk, user=request.user)
    notification.is_read = True
    notification.save()
    
    if notification.link:
        return redirect(notification.link)
    return redirect('dashboard')