from django.shortcuts import render,redirect
from django.urls import reverse
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from django.shortcuts import get_object_or_404
from .models import Payslip, UserProfile
from .tasks import generate_payslip_for_employee, add
from django.http import HttpResponse

# Create your views here.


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
    """
    Shows a list of all payslips generated for the logged-in employee.
    """
    try:
        profile = request.user.userprofile
        payslips = Payslip.objects.filter(employee=profile)
        
        paginator = Paginator(payslips, 12) # 12 payslips per page
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {
            'page_obj': page_obj
        }
        return render(request, 'my_payslips.html', context)
        
    except UserProfile.DoesNotExist:
        messages.error(request, "Your profile does not exist.")
        return redirect('dashboard')


# --- 3. View to DOWNLOAD/VIEW a specific payslip ---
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




from datetime import date
from django.http import HttpResponseRedirect # Important for redirecting back
from hrms_local.celery import app
@login_required
def generate_payslip_from_profile_view(request, user_id):
    """
    Handles POST request from the employee profile page to generate a payslip.
    """
    if request.method == 'POST':
        print("-----------------POST")
        # Get Month and Year from the hidden/POST fields on the profile page
        month = int(request.POST.get('month', date.today().month))
        year = int(request.POST.get('year', date.today().year))
        print(month, year)
        
        try:
            profile = UserProfile.objects.select_related('user').get(user_id=user_id)
            print(profile)
        except UserProfile.DoesNotExist:
            messages.error(request, "Error: Employee profile not found.")
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', reverse('employee-list')))

        # Check for existence of salary structure before queuing
        if not profile.salary_structure:
            print('missing salary structure')
            messages.warning(request, f"Cannot run payroll for {profile.user.full_name}: Missing Salary Structure.")
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', reverse('employee-list')))


        # 1. Queue the payroll task for the single employee
        generate_payslip_for_employee.delay(profile.id, year, month)
        # result =add.delay(3,5999)
        # print(result)
        
        
        messages.success(request, f"Payslip for {profile.user.full_name} ({month}/{year}) has been queued for generation.")
        
        # 2. Redirect back to the profile page
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', reverse('employee-list')))

    # For any GET request, just redirect them
    return redirect('employee-profile', user_id=user_id)
