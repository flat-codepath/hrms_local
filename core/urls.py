from django.urls import path
from . import views


urlpatterns = [
    path("", views.landing_page, name="landing-page"),
    path('dashboard/',views.dashboard, name="dashboard"),
    path('employees/', views.employee_list_view, name='employee-list'),
    path('employees/profile/<uuid:user_id>/', views.employee_profile_view, name='employee-profile'),
]