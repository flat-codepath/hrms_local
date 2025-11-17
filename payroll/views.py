from django.shortcuts import render,redirect
from django.urls import reverse
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .tasks import get_pay_cycle_dates
from attendence.models import Attendance,LeaveRequest

from django.shortcuts import get_object_or_404
from .models import Payslip, UserProfile
from core.utils import hr_required
from django.views.decorators.http import require_http_methods
from .tasks import generate_payslip_for_employee 
from django.http import HttpResponse

from datetime import date
from django.http import HttpResponseRedirect # Important for redirecting back
# Create your views here.

import logging
logger = logging.getLogger(__name__)


# --- 1. A view for HR to RUN PAYROLL ---
@login_required
def run_payroll_view(request):
    """
    A view for HR to trigger payroll for a given month/year for ALL employees.
    This should be a simple form.
    """
    if request.method == 'POST':
        month = int(request.POST.get('month')) # e.g., 11
        year = int(request.POST.get('year'))  # e.g., 2025
        
        profiles = UserProfile.objects.filter(salary_structure__isnull=False)
        
        for profile in profiles:
            # Send each employee's payslip to the Celery queue
            generate_payslip_for_employee.delay(profile.id, year, month)
            
        messages.success(request, f"Payroll run for {month}/{year} has been queued for {profiles.count()} employees.")
        return redirect('dashboard') # Or a dedicated payroll page
    
    # For GET, just show a simple form (you'd create this template)
    # return render(request, 'payroll/run_payroll.html')
    
    # For now, let's just redirect
    return redirect('dashboard')


# --- 2. View for EMPLOYEES to see their payslips ---
@login_required
def my_payslips_view(request):
    try:
        profile = request.user.userprofile
        payslips = Payslip.objects.filter(
            employee=profile,
            status='Paid'  # Only show payslips that HR has marked as paid
        )
        
        paginator = Paginator(payslips, 12) # 12 payslips per page
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {'page_obj': page_obj}
        return render(request, 'my_payslips.html', context)
        
    except UserProfile.DoesNotExist:
        messages.error(request, "Your profile does not exist.")
        return redirect('dashboard')




@login_required
def download_payslip_view(request, payslip_id):
    """
    Fetches a specific payslip and renders it in a template.
    (This can be converted to a PDF later).
    """
    profile = request.user.userprofile
    payslip = get_object_or_404(Payslip, id=payslip_id, employee=profile) # Security check
    
    context = {
        'payslip': payslip,
        'employee': payslip.employee
    }
    return render(request, 'payslip_template.html', context)



@login_required
@hr_required
def generate_payslip_from_profile_view(request, user_id):
    """
    Handles POST request from the employee profile page to generate a payslip.
    Includes validation to prevent future generation and check for data.
    """
    if request.method == 'POST':
        month = int(request.POST.get('month', timezone.localdate().month))
        year = int(request.POST.get('year', timezone.localdate().year))
        
        try:
            profile = UserProfile.objects.select_related('user').get(user_id=user_id)
           
        except UserProfile.DoesNotExist:
            messages.error(request, "Error: Employee profile not found.")
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', reverse('employee-list')))


        try:
            structure_exists = profile.salary_structure
            print(structure_exists,'--------------------------------======---')
        except UserProfile.salary_structure.RelatedObjectDoesNotExist:
             messages.warning(request, f"Cannot run payroll for {profile.user.full_name}: Missing Salary Structure.")
             return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

    
        # Get the pay cycle dates for the selected period
        try:
            start_date, end_date = get_pay_cycle_dates(year, month)
        except Exception:
             messages.error(request, "Payroll Settings not configured. Please contact admin.")
             return HttpResponseRedirect(request.META.get('HTTP_REFERER'))
        
        # if end_date >= timezone.localdate():
        #     messages.error(request, f"Cannot generate payslip for {month}/{year}: This pay cycle has not completed yet.")
        #     return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        # 3. Validation: Check for Any Activity 
        has_attendance = Attendance.objects.filter(employee=profile, date__range=(start_date, end_date)).exists()
        has_approved_leave = LeaveRequest.objects.filter(
            employee=profile, 
            status='approved', 
            start_date__lte=end_date, 
            end_date__gte=start_date
        ).exists()

        # if not has_attendance and not has_approved_leave:
        #     messages.warning(request, f"Cannot generate payslip for {profile.user.full_name}: No attendance or approved leave found in that pay cycle.")
        #     return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        # --- All Checks Passed: Queue the Task ---
        generate_payslip_for_employee.delay(profile.id, year, month)
        
        messages.success(request, f"Payslip for {profile.user.full_name} ({month}/{year}) has been queued for generation.")
        return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

    return redirect('employee-profile', user_id=user_id)

@login_required
@hr_required
def payroll_admin_view(request):
    """
    Shows all 'Generated' payslips, ready for HR to mark as 'Paid'.
    """
    pending_payslips = Payslip.objects.filter(status='Generated').select_related('employee__user')
    context = {
        'pending_payslips': pending_payslips
    }
    return render(request, 'payroll_admin.html', context)

@login_required
@hr_required
@require_http_methods(['POST'])
def mark_payslip_as_paid(request, payslip_id):
    """
    Marks a single payslip as 'Paid'.
    """
    payslip = get_object_or_404(Payslip, id=payslip_id, status='Generated')
    payslip.status = 'Paid'
    payslip.save()
    messages.success(request, f"Payslip for {payslip.employee.user.email} marked as Paid.")
    return redirect('payroll-admin')