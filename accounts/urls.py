from django.urls import path
from . import views
app_name = "accounts"

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/',views.logout_view,name='logout'),
    path("invite/", views.invite_employee, name="invite-employee"),
    path("accept/<str:token>/", views.accept_invite, name="accept-invite"),
]