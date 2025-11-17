from django.urls import path
from . import views

urlpatterns = [
    path('run/', views.run_payroll_view, name='run-payroll'),
    path('my-payslips/', views.my_payslips_view, name='my-payslips'),
    path('my-payslips/<uuid:payslip_id>/', views.download_payslip_view, name='download-payslip'),
    path('generate-payslip-from-profile/<uuid:user_id>',views.generate_payslip_from_profile_view,name='generate-payslip-from-profile'),
    path('payroll/admin/', views.payroll_admin_view, name='payroll-admin'),
    path('payroll/mark-paid/<uuid:payslip_id>/', views.mark_payslip_as_paid, name='mark-payslip-paid'),
]


