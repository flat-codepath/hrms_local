from django.urls import path
from . import views

urlpatterns = [
    path('run/', views.run_payroll_view, name='run-payroll'),
    path('my-payslips/', views.my_payslips_view, name='my-payslips'),
    path('my-payslips/<uuid:payslip_id>/', views.download_payslip_view, name='download-payslip'),
    path('generate-payslip-from-profile/<int:user_id>',views.generate_payslip_from_profile_view,name='generate-payslip-from-profile')
]


