from django.db import models
from django.contrib.auth.models import AbstractBaseUser
from django.contrib.auth.models import BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.signing import Signer
from django.urls import reverse
from django.utils import timezone

from core.models import Department
import uuid
# Create your models here.



# Create your views here.
class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)
    


class User(AbstractBaseUser,PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ROLE_CHOICES = [
        ("superadmin", "SuperAdmin"),
        ("hr", "HR"),
        ("teamlead", "TeamLead"),
        ("employee", "Employee"),
    ]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="employee")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)


    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.email
    

class Invite(models.Model):
    email = models.EmailField(unique=True)
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invitations_sent")
    role = models.CharField(max_length=20, choices=User.ROLE_CHOICES, default="employee")
    token = models.CharField(max_length=64, unique=True)

    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    
    def save(self, *args, **kwargs):
        if not self.token:
            signer = Signer()
            self.token = signer.sign(self.email + "|" + str(timezone.now().timestamp()))
        super().save(*args, **kwargs)

    def get_accept_url(self, request):
        return request.build_absolute_uri(reverse("accounts:accept-invite", kwargs={"token": self.token}))
    

    def __str__(self):
        return f"Invite for {self.email} by {self.invited_by.email}"
    




class UserProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    employee_id=models.CharField(max_length=20, unique=True, blank=True, null=True, editable=False)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="employees")

    # Personal details (editable by user)
    phone_number = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=[("male", "Male"), ("female", "Female"), ("other", "Other")],
        blank=True
    )
    profile_picture = models.ImageField(upload_to="profile_pictures/", null=True, blank=True)

    # --- NEW: Professional Details ---
    designation = models.CharField(max_length=100, blank=True, help_text="e.g. Software Engineer")
    date_of_joining = models.DateField(null=True, blank=True)
    is_wfh_allowed = models.BooleanField(default=False)

    # Office details (editable only by privileged employees)
    bank_name = models.CharField(max_length=100, blank=True, help_text="e.g. HDFC Bank")
    account_number = models.CharField(max_length=30, blank=True)
    IFSC_code = models.CharField(max_length=20, blank=True)
    pan_number = models.CharField(max_length=20, blank=True, verbose_name="PAN Number")
    uan = models.CharField(max_length=30, blank=True, verbose_name="Universal Account Number (UAN)")
    

    
    def save(self, *args, **kwargs):
        if self.employee_id is None:
            last_user=UserProfile.objects.order_by('-id').first()
            if last_user and last_user.employee_id:
                last_num = int(last_user.employee_id.replace("PTC", ""))
                new_num = last_num + 1
            else:
                new_num = 1 

            self.employee_id = f"PTC{new_num:03d}"
            super().save(*args, **kwargs)
        super().save(*args,**kwargs)



    def __str__(self):
        return f"{self.user} ({self.department})"



    