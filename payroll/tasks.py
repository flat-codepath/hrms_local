from celery import shared_task
from django.utils import timezone


from .models import UserProfile, SalaryStructure,  PayrollSettings, Payslip
from attendence.models import LeaveRequest,Attendance, Holiday

from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from decimal import Decimal

# --- Helper Function to get Pay Cycle Dates ---
def get_pay_cycle_dates(year, month):
    """
    Calculates the start and end dates for a pay cycle.
    e.g., for month=11 (Nov), cycle is 25th Oct to 24th Nov.
    """
    settings = PayrollSettings.objects.first() # Get the default settings
    
    # End date is simple: 24th of the given month
    pay_cycle_end = datetime(year, month, settings.pay_cycle_end_day).date()  #2025-11-25
    
    # Start date: Go to the 1st of the end month, go back 1 day, then set day to 25
    first_of_end_month = pay_cycle_end.replace(day=1) #2025-10-1
    last_of_prev_month = first_of_end_month - timedelta(days=1)  # 2025-10-31
    pay_cycle_start = last_of_prev_month.replace(day=settings.pay_cycle_start_day) #2025-10-26
    
    return pay_cycle_start, pay_cycle_end


# --- The Main Celery Task ---
@shared_task
def generate_payslip_for_employee(profile_id, year, month):
    try:
        employee = UserProfile.objects.get(id=profile_id)
        structure = employee.salary_structure
        settings = PayrollSettings.objects.first()
    except UserProfile.DoesNotExist:
        return f"Profile {profile_id} not found."
    except SalaryStructure.DoesNotExist:
        return f"Salary Structure for {employee.user.email} not found."
    except PayrollSettings.DoesNotExist:
        return "Payroll Settings not configured in admin."

    # --- 1. Define Pay Cycle and Date Range ---
    start_date, end_date = get_pay_cycle_dates(year, month)
    print(start_date,end_date)
    all_cycle_dates = [start_date + timedelta(days=x) for x in range((end_date - start_date).days + 1)]
    
    # --- 2. Get All Required Data ---
    paid_week_offs = [int(day_str) for day_str in settings.week_offs.split(',')]
    holidays = set(Holiday.objects.filter(date__range=(start_date, end_date)).values_list('date', flat=True))
    
    # Get all approved leave dates in this cycle
    approved_leave_dates = set()
    leaves = LeaveRequest.objects.filter(
        employee=employee, 
        status='approved', 
        start_date__lte=end_date, 
        end_date__gte=start_date
    )
    for day in all_cycle_dates:
        for leave in leaves:
            if leave.start_date <= day <= leave.end_date:
                approved_leave_dates.add(day)
                break

    # Get attendance records for this cycle
    attendance_records = {rec.date: rec.status for rec in Attendance.objects.filter(
        employee=employee, date__range=(start_date, end_date)
    )}
    
    # --- 3. Calculate LOP (Loss of Pay) Days ---
    total_working_days_in_cycle = 0
    lop_days = Decimal(0.0)
    
    for day in all_cycle_dates:
        # Check if it's a paid day off (week-off, holiday, or approved leave)
        if day.weekday() in paid_week_offs:
            continue # Paid, no LOP
        if day in holidays:
            continue # Paid, no LOP
        if day in approved_leave_dates:
            continue # Paid, no LOP

        # If we reach here, it's a "working day"
        total_working_days_in_cycle += 1 
        
        status = attendance_records.get(day)
        
        if status in ['present', 'wfh']:
            pass # 0 LOP
        elif status in ['late', 'half_day']:
            # As requested: late = half day salary, so 0.5 LOP
            lop_days += settings.late_penalty_as_lop 
        elif status == 'absent':
            lop_days += Decimal(1.0)
        elif status is None and day < timezone.localdate():
            # No record for a past working day = Absent
            lop_days += Decimal(1.0)
            
    # --- 4. Calculate Per-Day Rate for DEDUCTION ---
    # This is the most important part:
    # Per-day deduction = Full Monthly Gross / Total Working Days in *this* cycle
    if total_working_days_in_cycle == 0:
        return f"Error: 0 working days in cycle for {employee.user.email}"
        
    per_day_rate = structure.gross_monthly / Decimal(total_working_days_in_cycle) #22
    
    # --- 5. Calculate Final Payout ---
    total_lop_deduction = lop_days * per_day_rate
    final_gross_salary = structure.gross_monthly - total_lop_deduction
    
    # We must pro-rate all components based on the earned gross
    # (e.g., if gross is 90% of original, all components are 90%)
    payout_percentage = final_gross_salary / structure.gross_monthly
    
    # Create the payslip object
    payslip, created = Payslip.objects.update_or_create(
        employee=employee, month=month, year=year,
        defaults={
            'pay_cycle_start': start_date,
            'pay_cycle_end': end_date,
            'total_cycle_days': len(all_cycle_dates),
            'total_working_days': total_working_days_in_cycle,
            'paid_days': Decimal(total_working_days_in_cycle) - lop_days,
            'lop_days': lop_days,
            
            # Pro-rated earnings
            'basic_earned': structure.basic_monthly * payout_percentage,
            'hra_earned': structure.hra_monthly * payout_percentage,
            'travel_allowance_earned': structure.travel_allowance_monthly * payout_percentage,
            'medical_allowance_earned': structure.medical_allowance_monthly * payout_percentage,
            'special_allowance_earned': structure.special_allowance_monthly * payout_percentage,
            
            'gross_salary_earned': final_gross_salary,
            
            # Fixed deductions (as per your example)
            'professional_tax_deducted': structure.professional_tax_monthly,
            'employee_pf_deducted': structure.employee_pf_monthly * payout_percentage,
            
            # 'total_deductions': structure.professional_tax_monthly + (structure.employee_pf_monthly * payout_percentage),
            # 'net_salary': final_gross_salary - structure.total_deductions_monthly,
            'status': 'Generated'
        }
    )
    
    return f"Payslip {'created' if created else 'updated'} for {employee.user.email} for {month}/{year}."


import time
@shared_task
def add(x, y):
    time.sleep(5)  # simulate a long task
    return x + y
