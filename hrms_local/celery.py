from __future__ import absolute_import, unicode_literals
import os
from celery import Celery


# Set default Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hrms_local.settings')


# Create Celery app
app = Celery('hrms_local')


# Load settings from Django settings, using CELERY_ prefix
app.config_from_object('django.conf:settings', namespace='CELERY')

print(app)


# Auto-discover tasks from all registered Django app configs
app.autodiscover_tasks()



@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')



