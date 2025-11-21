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
from core.models import Department
from core.utils import hr_required
from django.views.decorators.http import require_http_methods
from .tasks import generate_payslip_for_employee 
from django.http import HttpResponse

from datetime import date
from decimal import Decimal
from django.http import HttpResponseRedirect # Important for redirecting back
# Create your views here.

import logging
logger = logging.getLogger(__name__)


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
def payroll_admin_view(request):
    today = timezone.localdate()
    
    # Calculate the cycle for the last COMPLETED month
    target_month = today.month - 1 if today.month > 1 else 12
    target_year = today.year if today.month > 1 else today.year - 1
    
    try:
        # Safely get the cycle dates (requires get_pay_cycle_dates helper from tasks.py)
        start_date, end_date = get_pay_cycle_dates(target_year, target_month)
    except Exception:
        # Fallback if Payroll Settings are missing
        start_date, end_date = None, None

    # --- 1. Fetch Payslip Data for Target Cycle ---
    if start_date and end_date:
        cycle_payslips = Payslip.objects.filter(
            pay_cycle_start=start_date,
            pay_cycle_end=end_date
        )
    else:
        cycle_payslips = Payslip.objects.none()

    # --- 2. Calculate KPIs ---
    total_net_liability = Decimal(0.00)
    total_net_paid = Decimal(0.00)
    
    for payslip in cycle_payslips:
        # Total Liability for the chart is the sum of all calculated net salaries
        total_net_liability += payslip.net_salary

        if payslip.status == 'Paid':
            total_net_paid += payslip.net_salary
    
    # Status Counts
    total_count = cycle_payslips.count()
    paid_count = cycle_payslips.filter(status='Paid').count()
    
    # Action required includes Generated, Pending, Generating, Error
    action_required_count = cycle_payslips.filter(
        status__in=['Generated', 'Pending', 'Generating', 'Error']
    ).count()
    
    # --- 3. Prepare Context for Charts and Lists ---
    
    # Chart 1: Financials
    financial_data = {
        'total_paid': total_net_paid,
        'remaining_liability': total_net_liability - total_net_paid,
    }
    
    # Chart 2: Status
    status_data = {
        'paid': paid_count,
        'action_required': action_required_count,
    }

    # Lists (Re-use previous logic, filtered by target cycle)
    action_required = cycle_payslips.filter(
        status__in=['Generated', 'Pending', 'Generating', 'Error']
    ).select_related('employee__user').order_by('-generated_at')

    history = cycle_payslips.filter(status='Paid').select_related('employee__user').order_by('-generated_at')

    context = {
        'target_month': target_month,
        'target_year': target_year,
        'financial_data': financial_data,
        'status_data': status_data,
        'action_required': action_required,
        'history': history,
        'total_payslip_count': total_count,
    }
    return render(request, 'payroll_list.html', context)


@login_required
@hr_required
def payslip_detail_admin_view(request, pk):
    payslip = get_object_or_404(Payslip.objects.select_related('employee__user'), id=pk)
    
    other_payslips = Payslip.objects.filter(
        employee=payslip.employee
    ).exclude(id=pk).order_by('-year', '-month')
    
    context = {
        'payslip': payslip,
        'other_payslips': other_payslips,
    }
    return render(request, 'payslip_detail_admin.html', context)


@login_required
@hr_required
def check_payslip_status_api(request, pk):
    payslip = get_object_or_404(Payslip, id=pk)
    return JsonResponse({
        'status': payslip.status,
        'pdf_url': payslip.pdf_file.url if payslip.pdf_file else None
    })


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

