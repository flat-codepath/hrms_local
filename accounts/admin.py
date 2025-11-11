from django.contrib import admin
from .models import User, Invite,UserProfile
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.forms import ModelForm
# Register your models here.


class UserAdmin(BaseUserAdmin):
    list_display = ('email', 'full_name', 'role', 'is_staff', 'is_superuser')
    search_fields = ('email', 'full_name')
    ordering = ('email',)
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Info', {'fields': ('full_name','role')}),
        ('Permissions', {'fields': ('is_active','is_staff','is_superuser')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'full_name', 'password1', 'password2'),
        }),
    )

admin.site.register(User, UserAdmin)
admin.site.register(Invite)
admin.site.register(UserProfile)