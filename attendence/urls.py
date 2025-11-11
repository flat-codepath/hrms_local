from django.urls import path
from . import views


urlpatterns = [
    path('add-attendance/',views.add_attendance,name='add-attendance'),


    path('leave/detail/<uuid:pk>/', views.leave_request_detail, name='leave-detail'),
    # URL to approve a leave request
    path('leave/approve/<uuid:pk>/', views.approve_leave, name='approve-leave'),
    # URL to reject a leave request
    path('leave/reject/<uuid:pk>/', views.reject_leave, name='reject-leave'),
    # URL to mark a notification as read and redirect
    path('notification/read/<uuid:pk>/', views.mark_notification_as_read, name='mark-as-read'),
]