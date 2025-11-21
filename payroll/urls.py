from django.urls import path
from . import views

urlpatterns = [
    path('generate-payslip-from-profile/<uuid:user_id>',views.generate_payslip_from_profile_view,name='generate-payslip-from-profile'),
    path('admin-view/',views.payroll_admin_view, name='payroll-admin'),
    path('admin-view/payslip/<uuid:pk>/', views.payslip_detail_admin_view, name='payslip-detail-admin'),

    
    # API endpoint for polling  
    # URL to handle the "Mark as Paid" / "Delete" actions
    path('api/payslip-status/<uuid:pk>/', views.check_payslip_status_api, name='api-check-payslip-status'),
    path('payslip-action/<uuid:pk>/', views.update_payslip_status_view, name='update-payslip-status'),


    path('my-payslips/', views.employee_payslip_portal_view, name='my-payslips'),
    path('my-payslips/<uuid:pk>/', views.employee_payslip_portal_view, name='my-payslip-detail'),
]