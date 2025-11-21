import os
from django.conf import settings
from django.template.loader import get_template
from django.http import HttpResponse
from io import BytesIO
from xhtml2pdf import pisa
from django.core.files import File
from .models import Payslip # Assuming Payslip is in .models

def render_to_pdf(template_src, context_dict={}):
    """Renders a Django HTML template to a PDF file."""
    template = get_template(template_src)
    html = template.render(context_dict)
    
    result = BytesIO()
    
    # link_callback handles internal paths like CSS/images
    def link_callback(uri, rel):
        sUrl = settings.STATIC_URL      # Typically /static/
        sRoot = settings.STATIC_ROOT    # Typically /path/to/static
        mUrl = settings.MEDIA_URL       # Typically /media/
        mRoot = settings.MEDIA_ROOT     # Typically /path/to/media

        if uri.startswith(mUrl):
            path = os.path.join(mRoot, uri.replace(mUrl, ""))
        elif uri.startswith(sUrl):
            path = os.path.join(sRoot, uri.replace(sUrl, ""))
        else:
            return uri  # Allow external links
            
        return path
    
    # Convert HTML to PDF
    pisa_status = pisa.CreatePDF(
        html, dest=result, 
        link_callback=link_callback, 
        encoding='utf-8' # Important for special characters
    )
    
    if pisa_status.err:
        return None # Error during generation
    return result # The PDF file as a BytesIO object

def generate_payslip_pdf(payslip_id, employee_data):
    """Fetches data, generates PDF, and saves it to the Payslip model."""
    try:
        payslip = Payslip.objects.get(id=payslip_id)
    except Payslip.DoesNotExist:
        return False

    # 1. Prepare Context Data (Model data + additional calculations)
    context = {
        'payslip': payslip,
        'employee': payslip.employee.user,
        # Assume your employee profile has all the data points from the sample PDF
        'data': employee_data, 
        'company_name': 'Crossbow Global Marketplace solutions pvt.Ltd',
        'logo_path': os.path.join(settings.STATIC_ROOT, 'images/logo.png'), # Use your actual logo path
        # ... add all data points (LOP days, basic, HRA, PT, PF, etc.) ...
    }
    
    # 2. Render and Generate PDF
    pdf = render_to_pdf('payroll/payslip_pdf_template.html', context)

    if pdf:
        # 3. Save the PDF to the Payslip model
        filename = f"payslip_{payslip.employee.employee_id}_{payslip.month}_{payslip.year}.pdf"
        payslip.pdf_file.save(filename, File(pdf), save=True)
        return True
    
    return False

# You would call this function inside your Celery task:
# generate_payslip_pdf(payslip.id, employee_data_for_template)