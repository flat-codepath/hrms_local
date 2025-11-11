from django.shortcuts import render,redirect,get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.contrib import messages
from django.db.models import Count
from django.core.paginator import Paginator

from attendence.models import Attendance,Holiday,LeaveRequest
from accounts.models import User,UserProfile,Invite
from accounts.forms import UserUpdateForm,HRProfileUpdateForm
from .utils import get_client_ip
from .models import OfficeIP,Department



from datetime import date, datetime,timedelta
import itertools
import calendar

# Create your views here.
def landing_page(request):
    if request.user.is_authenticated:
            return redirect('dashboard')
    return render(request, 'landing_page.html')



# Dynamic Dashboard View 
@login_required 
def dashboard(request):
    
    now = datetime.now()
    today = date.today()
    
    context = {
        # 'full_name': request.user.full_name or request.user.email,
        # 'current_date': now.strftime('%A, %d-%m-%Y'),
        # 'greeting': "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening",
    }
    
    if request.user.role == "employee":
        # --- NEW: IP and WFH-permission check ---
        try:
            profile = UserProfile.objects.get(user=request.user)
            user_ip = get_client_ip(request)
            print(user_ip,'--------------------------------------------------------------')
            
            is_office_ip = OfficeIP.objects.filter(ip_address=user_ip).exists()
            is_wfh_allowed = profile.is_wfh_allowed
            
            context['is_office_ip'] = is_office_ip
            context['is_wfh_allowed'] = is_wfh_allowed
            
            # --- A. All-Time Stats ---
            all_attendance = Attendance.objects.filter(employee=profile)
            all_time_stats = all_attendance.values('status').annotate(count=Count('status'))
            stats_dict = {s['status']: s['count'] for s in all_time_stats}
            
            context['total_present_days'] = stats_dict.get('present', 0)
            context['total_absent_days'] = stats_dict.get('absent', 0)
            context['total_half_days'] = stats_dict.get('half_day', 0)
            context['total_late_days'] = stats_dict.get('late', 0)

            # --- B. Today's Status ---
            today_attendance = all_attendance.filter(date=today).first()
            context['today_attendance'] = today_attendance # Pass the whole object
            context['todays_status'] = today_attendance.status if today_attendance else "Not Marked"

            # --- C. Monthly Summary (Left Column) ---
            # (This logic is efficient and remains the same as the previous step)
            month_start = today.replace(day=1)
            days_in_month = calendar.monthrange(today.year, today.month)[1]
            all_month_dates = [today.replace(day=d) for d in range(1, days_in_month + 1)]
            holidays_this_month = Holiday.objects.filter(date__year=today.year, date__month=today.month)
            holiday_dates = holidays_this_month.values_list('date', flat=True)
            month_attendance_records = {rec.date: rec.status for rec in all_attendance.filter(date__gte=month_start, date__lte=today)}

            month_working_days, month_present_count, month_absent_count = 0, 0, 0
            for day in all_month_dates:
                if day > today: break
                weekday = day.weekday()
                if weekday in [5, 6] or day in holiday_dates:
                    if day not in holiday_dates: continue # Skip weekend
                    month_present_count += 1 # Count holiday as present
                    continue
                month_working_days += 1
                status = month_attendance_records.get(day)
                if status in ['present', 'half_day', 'late']: month_present_count += 1
                elif status == 'absent' or status is None: month_absent_count += 1
                
            context['monthly_summary'] = {'working_days': month_working_days, 'present_days': month_present_count, 'absent_days': month_absent_count}
            context['holidays_this_month'] = holidays_this_month
            
            # --- D. Detailed Attendance Log (Right Column) ---
            year_start = today.replace(day=1, month=1)
            year_attendance_records = all_attendance.filter(date__gte=year_start).order_by('-date')
            grouped_records = {}
            key_func = lambda x: x.date.strftime('%B %Y')
            for month_year, records in itertools.groupby(year_attendance_records, key=key_func):
                grouped_records[month_year] = list(records)
            
            context['attendance_by_month'] = grouped_records
            context['current_month_key'] = today.strftime('%B %Y')
            
            template_name = 'dashboards/employee_dashboard.html'

        except UserProfile.DoesNotExist:
            context['error'] = "User profile not found. Please contact HR."
            template_name = 'dashboards/employee_dashboard.html'
            
    elif request.user.role in ['hr', 'superadmin']:
       # --- HR / SUPERADMIN DASHBOARD ---
        
        # KPI Cards
        context['total_employees'] = UserProfile.objects.count()
        context['pending_invites'] = Invite.objects.filter(accepted=False).count()
        
        # Leave Requests Lists
        context['pending_leaves'] = LeaveRequest.objects.filter(status='pending').select_related('employee__user')
        context['approved_leaves'] = LeaveRequest.objects.filter(status='approved').select_related('employee__user').order_by('-start_date')[:10] # Show 10 most recent
        
        # Department Attendance Graph Data
        departments = Department.objects.all()
        dept_attendance_data = []
        for dept in departments:
            total_in_dept = dept.employees.count()
            if total_in_dept > 0:
                present_today = Attendance.objects.filter(
                    employee__department=dept, 
                    date=today, 
                    status__in=['present', 'late', 'half_day']
                ).count()
                absent_today = total_in_dept - present_today # Simple calculation
            else:
                present_today = 0
                absent_today = 0
            
            dept_attendance_data.append({
                'name': dept.name,
                'present': present_today,
                'absent': absent_today
            })
            
        context['dept_attendance_data'] = dept_attendance_data
        
        return render(request, 'dashboards/hr_dashboard.html', context)
        
    elif request.user.role == 'teamlead':
        # --- It's a Team Lead: Show team stats ---
        # (Example logic, you would need to implement team models)
        # my_team = UserProfile.objects.filter(team=request.user.profile.team)
        # context['team_size'] = my_team.count()
        # context['team_on_leave_today'] = ...
        
        template_name = 'dashboards/teamlead_dashboard.html'
        
    else:
        # Fallback for any other roles
        template_name = 'dashboards/employee_dashboard.html'
        
    return render(request, template_name, context)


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
def employee_list_view(request):
    """
    Displays all employees, filterable by department and with pagination.
    """
    departments = Department.objects.all()
    selected_dept_id = request.GET.get('dept') # Get department from URL

    # Start with all profiles, efficiently fetching related user and department data
    employee_query = UserProfile.objects.select_related('user', 'department').all().order_by('user__full_name')

    if selected_dept_id:
        # Filter the query if a department is selected
        employee_query = employee_query.filter(department_id=selected_dept_id)
        
    # Apply Pagination
    paginator = Paginator(employee_query, 20) # Show 20 employees per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'departments': departments,
        'page_obj': page_obj, # Send the paginated object to the template
        'selected_dept_id': selected_dept_id,
    }
    return render(request, 'employee/employee_list.html', context)


@login_required
@hr_required
def employee_profile_view(request, user_id):
    """
    Handles both displaying and updating a specific employee's profile
    AND showing their attendance log.
    """
    user_to_edit = get_object_or_404(User, id=user_id)
    profile_to_edit = get_object_or_404(UserProfile, user=user_to_edit)
    
    if request.method == 'POST':
        # If the form is being submitted, process the data
        user_form = UserUpdateForm(request.POST, instance=user_to_edit)
        profile_form = HRProfileUpdateForm(request.POST, request.FILES, instance=profile_to_edit)
        
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, f"{user_to_edit.full_name}'s profile has been updated.")
            # Redirect back to the same page to see the changes
            return redirect('employee-profile', user_id=user_id) 
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        # If it's a GET request, create the forms pre-filled with data
        user_form = UserUpdateForm(instance=user_to_edit)
        profile_form = HRProfileUpdateForm(instance=profile_to_edit)

    # Get the employee's 30 most recent attendance records for the log
    attendance_records = Attendance.objects.filter(employee=profile_to_edit).order_by('-date')[:30]

    context = {
        'user_form': user_form,
        'profile_form': profile_form,
        'user_to_edit': user_to_edit,
        'attendance_records': attendance_records,
    }
    return render(request, 'employee/employee_profile.html', context)

