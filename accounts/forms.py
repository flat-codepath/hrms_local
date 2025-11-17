from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import User,UserProfile
from core.models import Department

class InviteForm(forms.Form):
    email = forms.EmailField()
    role = forms.ChoiceField(choices=User.ROLE_CHOICES)

class AcceptInviteForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)
    class Meta:
        model = User
        fields = ["full_name", "password"]


class UserUpdateForm(forms.ModelForm):
    """ Form for updating basic User info (controlled by HR) """
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    full_name = forms.CharField(max_length=255, required=False, 
                                widget=forms.TextInput(attrs={'class': 'form-control'}))
    
    class Meta:
        model = User
        fields = ['full_name', 'email']

# class ProfileUpdateForm(forms.ModelForm):
#     """ Form for updating UserProfile info (controlled by HR) """
#     phone_number = forms.CharField(max_length=15, required=False, 
#                             widget=forms.TextInput(attrs={'class': 'form-control'}))
#     department = forms.ModelChoiceField(queryset=Department.objects.all(), required=False, 
#                                         widget=forms.Select(attrs={'class': 'form-select'}))
#     is_wfh_allowed = forms.BooleanField(required=False, 
#                                         widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))
    
#     class Meta:
#         model = UserProfile
#         fields = ['phone_number', 'department', 'is_wfh_allowed']

# This form is specifically for HR to edit all sensitive and personal details
class HRProfileUpdateForm(forms.ModelForm):
    # Use a proper date widget for date_of_birth
    date_of_birth = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}), 
        required=False
    )
    
    class Meta:
        model = UserProfile
        fields = [
            'department', 'phone_number', 'address', 'date_of_birth', 'gender',
            'account_number', 'IFSC_code', 'is_wfh_allowed','profile_picture'
        ]
        # Apply Bootstrap classes directly to the form widgets
        widgets = {
            'department': forms.Select(attrs={'class': 'form-select'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'account_number': forms.TextInput(attrs={'class': 'form-control'}),
            'IFSC_code': forms.TextInput(attrs={'class': 'form-control'}),
            'is_wfh_allowed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'profile_picture': forms.ClearableFileInput(attrs={'class': 'form-control'})
        }