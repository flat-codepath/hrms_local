from django.db import models
import uuid



class Company(models.Model):
    name = models.CharField(max_length=255, default="Your Company")
    logo = models.ImageField(upload_to='company_logo/', null=True, blank=True)
    email = models.EmailField(blank=True, null=True)
    web = models.URLField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    cin_number = models.CharField(max_length=50, blank=True, null=True)
    gst_number = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return self.name
        
    class Meta:
        verbose_name_plural = "Companies"

    # We use a static method to easily fetch the single company instance
    @staticmethod
    def get_company():
        return Company.objects.first()


# Create your models here.
class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    start_time = models.TimeField()   # Office in-time
    end_time = models.TimeField()     # Office out-time
    half_day_cutoff = models.TimeField()  # After this time → half day
    late_grace_period = models.DurationField(default=0)  # e.g., 15 mins

    def __str__(self):
        return self.name
    
class OfficeIP(models.Model):
    name = models.CharField(max_length=100, help_text="e.g., 'Main Office WiFi', 'Building A LAN'")
    ip_address = models.GenericIPAddressField(unique=True, 
                                            help_text="The static IP address of the office.")
    
    def __str__(self):
        return f"{self.name} ({self.ip_address})"


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The user who will RECEIVE the notification
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, 
                             related_name="notifications")
    
    title = models.CharField(max_length=100)
    body = models.TextField(max_length=255)
    link = models.URLField(max_length=255, blank=True, null=True, 
                           help_text="URL to redirect to on click")
    
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notification for {self.user.email}: {self.title}"
