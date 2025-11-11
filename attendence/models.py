from django.db import models
import uuid
from django.utils import timezone
from accounts.models import UserProfile,User

# Create your models here.
class Attendance(models.Model):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("half_day", "Half Day"),
        ("late", "Late"),
        ("absent", "Absent"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField(default=timezone.now)
    check_in_time = models.DateTimeField(null=True, blank=True)
    check_out_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")

    # IP and WFH tracking
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    work_mode = models.CharField(
        max_length=20,
        choices=[("office", "Office"), ("wfh", "Work From Home")],
        default="office"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("employee", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.employee.user.email} - {self.date} ({self.status})"


class Holiday(models.Model):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f"{self.name} ({self.date.strftime('%d-%b-%Y')})"

 

class LeaveRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(UserProfile, on_delete=models.CASCADE, 
                                 related_name="leave_requests")
    
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField(max_length=500, help_text="Reason for the leave")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, 
                              default="pending")
    
    # Who handled this request?
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, 
                                    null=True, blank=True, 
                                    related_name="approved_leaves")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee.user.email} - {self.start_date} to {self.end_date}"

    @property
    def total_days(self):
        # Calculate the number of days (inclusive)
        return (self.end_date - self.start_date).days + 1