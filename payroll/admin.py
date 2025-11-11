from django.contrib import admin
from .models import SalaryStructure,PayrollSettings,Payslip
# Register your models here.
admin.site.register(SalaryStructure)
admin.site.register(PayrollSettings)
admin.site.register(Payslip)
