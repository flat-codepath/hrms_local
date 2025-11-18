from django.shortcuts import render,redirect
from django.http  import JsonResponse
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

#1. View for EMPLOYEES to see their payslips 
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

        # generate_payslip_for_employee.delay(profile.id, year, month)
        payslip, created = Payslip.objects.get_or_create(
            employee=profile, 
            month=month, 
            year=year
        )

        if not created and payslip.status in ['Generated', 'Paid']:
            messages.info(request, "This payslip has already been generated.")
            return redirect('payslip-detail-admin', pk=payslip.id)
        
        payslip.status = 'Generating'
        payslip.save(update_fields=['status'])

        generate_payslip_for_employee.delay(payslip.id)
        return redirect('payslip-detail-admin', pk=payslip.id)
        
    
    return redirect('employee-profile', user_id=user_id)





@login_required
@hr_required
def payslip_detail_admin_view(request, pk):
    payslip = get_object_or_404(Payslip.objects.select_related('employee__user'), id=pk)
    
    # Get all other payslips for this employee, in "folder" style
    other_payslips = Payslip.objects.filter(
        employee=payslip.employee
    ).exclude(id=pk).order_by('-year', '-month')
    
    context = {
        'payslip': payslip,
        'other_payslips': other_payslips,
    }
    return render(request, 'payslip_detail_admin.html', context)



# 3. NEW: The Polling API
@login_required
@hr_required
def check_payslip_status_api(request, pk):
    payslip = get_object_or_404(Payslip, id=pk)
    return JsonResponse({
        'status': payslip.status,
        'pdf_url': payslip.pdf_file.url if payslip.pdf_file else None
    })


# 4. NEW: The Action View (Mark as Paid/Delete)
@login_required
@hr_required
@require_http_methods(['POST'])
def update_payslip_status_view(request, pk):
    payslip = get_object_or_404(Payslip, id=pk)
    action = request.POST.get('action')

    if action == 'mark_paid':
        payslip.status = 'Paid'
        payslip.save(update_fields=['status'])
        messages.success(request, f"Payslip marked as 'Paid'. It is now visible to the employee.")
    
    elif action == 'mark_pending':
        payslip.status = 'Generated'
        payslip.save(update_fields=['status'])
        messages.warning(request, f"Payslip status reset to 'Generated'.")
    
    elif action == 'delete':
        employee_id = payslip.employee.user_id
        payslip.delete()
        messages.error(request, "The payslip has been deleted.")
        # After deletion, redirect back to the main employee profile
        return redirect('employee-profile', user_id=employee_id)

    return redirect('payslip-detail-admin', pk=pk)




@login_required
def employee_payslip_portal_view(request, pk=None):
    try:
        profile = request.user.userprofile
        
        all_payslips = Payslip.objects.filter(
            employee=profile, 
            status='Paid'
        ).order_by('-year', '-month')

       
        if not all_payslips.exists():
            return render(request, 'employee_payslip_portal.html', {
                'active_payslip': None, 
                'payslips_list': []
            })
        
        if pk:
            active_payslip = get_object_or_404(all_payslips, id=pk)
        else:
            active_payslip = all_payslips.first()

        context = {
            'active_payslip': active_payslip,
            'payslips_list': all_payslips,
        }
        return render(request, 'employee_payslip_portal.html', context)

    except UserProfile.DoesNotExist:
        messages.error(request, "Profile not found.")
        return redirect('dashboard')


