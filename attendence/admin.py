from django.contrib import admin
from .models import Attendance,Holiday,LeaveRequest


# Register your models here.
admin.site.register(Attendance)

@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ('name', 'date')
    search_fields = ('name',)
    list_filter = ('date',)


admin.site.register(LeaveRequest)