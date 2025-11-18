from django.db import models
from django.db import models
from django.conf import settings
from accounts.models import UserProfile
import uuid


# Create your models here.


class PayrollSettings(models.Model):
    name = models.CharField(max_length=100, default="Default Settings", unique=True)
    
    pay_cycle_start_day = models.IntegerField(default=25, 
        help_text="Day of the *previous* month to start the cycle (e.g., 25)")
    pay_cycle_end_day = models.IntegerField(default=24, 
        help_text="Day of the *current* month to end the cycle (e.g., 24)")
    
    # When is payday? e.g., 1st of next month
    pay_day = models.IntegerField(default=1) 
    
    # 0.5 = Half day's pay is deducted
    late_penalty_as_lop = models.DecimalField(max_digits=3, decimal_places=2, default=0.5,
        help_text="e.g., 0.5 for a half-day Loss of Pay")
       
    # (0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun)
    week_offs = models.CharField(max_length=15, default="5,6", 
        help_text="Comma-separated weekdays (0-6, Mon=0, Sun=6) that are paid week-offs")

    def __str__(self):
        return self.name 
    


class SalaryStructure(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.OneToOneField('accounts.UserProfile', on_delete=models.CASCADE, 
                                    related_name="salary_structure")
    
    ctc = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, 
                              help_text="Total Annual CTC")
    
    # MONTHLY EARNINGS (as per your example)
    basic_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    hra_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    travel_allowance_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    medical_allowance_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    special_allowance_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    # MONTHLY DEDUCTIONS (as per your example)
    professional_tax_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=200.00)
    employee_pf_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=1000.00)

    def __str__(self):
        return f"Salary Structure for {self.employee.user.email}"
        
    @property
    def gross_monthly(self):
        # Calculates the total monthly earnings
        return (self.basic_monthly + self.hra_monthly + self.travel_allowance_monthly + 
                self.medical_allowance_monthly + self.special_allowance_monthly)

    @property
    def total_deductions_monthly(self):
        return self.professional_tax_monthly + self.employee_pf_monthly



# This model stores the *result* of a payroll calculation.
class Payslip(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey('accounts.UserProfile', on_delete=models.CASCADE, 
                                 related_name="payslips")
    
    month = models.IntegerField()
    year = models.IntegerField()
    
    pay_cycle_start = models.DateField(null=True, blank=True)
    pay_cycle_end = models.DateField(null=True,blank=True)
    
    # Calculation Summary
    total_cycle_days = models.IntegerField(null=True, blank=True)
    total_working_days = models.IntegerField(help_text="Days in cycle, minus week-offs & holidays",default=0)
    paid_days = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    lop_days = models.DecimalField(max_digits=5, decimal_places=2, help_text="Loss of Pay days", default=0.0)

    # Earned Components (Pro-rated)
    basic_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    hra_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    travel_allowance_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    medical_allowance_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    special_allowance_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    
    gross_salary_earned = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)

    # Deductions
    professional_tax_deducted = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    employee_pf_deducted = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)
    net_salary = models.DecimalField(max_digits=10, decimal_places=2,default=0.0)

    # Status
    status = models.CharField(max_length=20, default="Generated")
    pdf_file = models.FileField(upload_to='payslips/%Y/%m/', null=True, blank=True)

    STATUS_CHOICES = [
        ('Pending', 'Pending Generation'), # Default state before task runs
        ('Generating', 'Generating...'),     # Task is running
        ('Generated', 'Generated (Awaiting Payment)'), # Task is done, HR must review
        ('Paid', 'Paid (Visible to Employee)'),
        ('Error', 'Error'),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Generated")
    generated_at = models.DateTimeField(auto_now_add=True)

    # def save(self, *args, **kwargs):
    #     super().save(*args, **kwargs) 

    class Meta:
        ordering = ['-year', '-month']
        unique_together = ('employee', 'month', 'year')

    def __str__(self):
        return f"Payslip for {self.employee.user.email} - {self.month}/{self.year}"
    

