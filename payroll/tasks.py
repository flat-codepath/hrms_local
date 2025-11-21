from celery import shared_task
from django.utils import timezone


from .models import UserProfile, SalaryStructure,  PayrollSettings, Payslip
from core.models import Company
from attendence.models import LeaveRequest,Attendance, Holiday
from django.template.loader import render_to_string

from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from decimal import Decimal
from weasyprint import HTML
from django.core.files.base import ContentFile
from .utils import render_to_pdf

import logging
logger = logging.getLogger(__name__)


# Helper Function to get Pay Cycle Dates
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



@shared_task
def generate_payslip_for_employee(payslip_id):
    try:
        payslip = Payslip.objects.select_related('employee__user', 'employee__department').get(id=payslip_id)
        employee = payslip.employee
        structure = employee.salary_structure
        settings = PayrollSettings.objects.first()
        company_info = Company.get_company()
    except Exception as e:
        Payslip.objects.filter(id=payslip_id).update(status='Error')
        return f"Error fetching data for payslip {payslip_id}: {e}"
    

    #1. Define Pay Cycle and Date Range
    start_date, end_date = get_pay_cycle_dates(payslip.year, payslip.month)
    all_cycle_dates = [start_date + timedelta(days=x) for x in range((end_date - start_date).days + 1)]
    
    #2. Get All Required Data 
    paid_week_offs = [int(day_str) for day_str in settings.week_offs.split(',')]
    holidays = set(Holiday.objects.filter(date__range=(start_date, end_date)).values_list('date', flat=True))
    
    approved_leave_dates = set()
    leaves = LeaveRequest.objects.filter(employee=employee, status='approved', start_date__lte=end_date, end_date__gte=start_date)
    for day in all_cycle_dates:
        for leave in leaves:
            if leave.start_date <= day <= leave.end_date:
                approved_leave_dates.add(day)
                break

    attendance_records = {rec.date: rec.status for rec in Attendance.objects.filter(
        employee=employee, date__range=(start_date, end_date)
    )}
    
    # --- 3. Calculate LOP (Loss of Pay) Days ---
    total_working_days_in_cycle = 0
    lop_days = Decimal(0.0)
    
    for day in all_cycle_dates:
        if day.weekday() in paid_week_offs or day in holidays or day in approved_leave_dates:
            continue # Paid day off
        
        total_working_days_in_cycle += 1
        status = attendance_records.get(day)
        
        if status in ['present', 'wfh']: pass
        elif status in ['late', 'half_day']: lop_days += settings.late_penalty_as_lop 
        elif status == 'absent': lop_days += Decimal(1.0)
        elif status is None and day < timezone.localdate():
            lop_days += Decimal(1.0) # Absent
            
    #Calculate Per-Day Rate & Final Payout 
    if total_working_days_in_cycle == 0:
        # This handles a month of all holidays/leave (e.g., maternity)
        per_day_rate = Decimal(0.0)
        total_lop_deduction = Decimal(0.0)
    else:
        per_day_rate = structure.gross_monthly / Decimal(total_working_days_in_cycle)
        total_lop_deduction = lop_days * per_day_rate
        
    final_gross_salary = structure.gross_monthly - total_lop_deduction
    payout_percentage = final_gross_salary / structure.gross_monthly if structure.gross_monthly > 0 else 0
    
    # 5. Prepare Payslip Data Dictionary
    payslip_data = {
        'month': payslip.month,
        'year':payslip.year,
        'pay_cycle_start': start_date,
        'pay_cycle_end': end_date,
        'total_cycle_days': len(all_cycle_dates),
        'total_working_days': total_working_days_in_cycle,
        'paid_days': Decimal(total_working_days_in_cycle) - lop_days,
        'lop_days': lop_days,
        'basic_earned': structure.basic_monthly * payout_percentage,
        'hra_earned': structure.hra_monthly * payout_percentage,
        'travel_allowance_earned': structure.travel_allowance_monthly * payout_percentage,
        'medical_allowance_earned': structure.medical_allowance_monthly * payout_percentage,
        'special_allowance_earned': structure.special_allowance_monthly * payout_percentage,
        'gross_salary_earned': final_gross_salary,
        'professional_tax_deducted': structure.professional_tax_monthly,
        'employee_pf_deducted': structure.employee_pf_monthly * payout_percentage,
        'total_deductions': structure.professional_tax_monthly + (structure.employee_pf_monthly * payout_percentage),
        'net_salary': final_gross_salary - (structure.professional_tax_monthly + (structure.employee_pf_monthly * payout_percentage)),
    }
    
    # NEW: Generate PDF
    # try:
    #     context = {'payslip': payslip_data, 'employee': employee,'company': company_info}
    #     html_string = render_to_string('payslip_pdf2.html', context)
    #     logger.info(f"Generated HTML for {employee.user.email}:\n{html_string}")
    #     pdf = HTML(string=html_string).write_pdf()
        
    #     pdf_name = f"Payslip_{employee.employee_id}_{payslip.year}_{payslip.month}.pdf"
    #     pdf_file = ContentFile(pdf, name=pdf_name)
        
    #     # Add the file to our data dictionary
    #     payslip_data['pdf_file'] = pdf_file
    
    # except Exception as e:
    #     payslip_data['status'] = 'Error'
    #     return f"Error generating PDF for {employee.user.email}: {e}"
    try:
        context = {
            'payslip': payslip_data, 
            'employee': employee,
            'company': company_info,
        }
        
        # Generate PDF binary data
        pdf_content = render_to_pdf('payslip_pdf_template.html', context)
        
        if pdf_content:
            pdf_name = f"Payslip_{employee.employee_id}_{payslip.year}_{payslip.month}.pdf"
            # Save to ContentFile
            payslip_data['pdf_file'] = ContentFile(pdf_content, name=pdf_name)
            payslip_data['status'] = 'Generated'
        else:
            payslip_data['status'] = 'Error' # PDF generation failed
            
    except Exception as e:
        print(f"PDF Error: {e}")
        payslip_data['status'] = 'Error'

    # Save All Data to the Payslip Object
    for key, value in payslip_data.items():
        setattr(payslip, key, value)
    payslip.save()
    
    return f"Payslip {payslip_id} processed with status: {payslip.status}"

