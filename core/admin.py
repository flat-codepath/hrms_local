from django.contrib import admin
from .models import Department,OfficeIP,Notification

# Register your models here.

admin.site.register(Department)

admin.site.register(OfficeIP)

admin.site.register(Notification)