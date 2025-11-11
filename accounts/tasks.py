from celery import shared_task
from django.template.loader import render_to_string
from django.core.mail import send_mail, EmailMultiAlternatives


class Utils:
    @shared_task
    def email_sender(subject, message, from_email, recipient_list, html_message=None, context=None):
        # Implement email sending logic here
        if html_message  == 'invite_template.html':
            print(f"Sending invitation email to {recipient_list} with subject '{subject}'")
            html_content = render_to_string(html_message, context)

        try:
            if html_message:
                msg = EmailMultiAlternatives(subject, message, from_email, recipient_list)
                msg.attach_alternative(html_content, "text/html")
                msg.send()
            else:
                send_mail(subject, message, from_email, recipient_list)
        except Exception as e:
            print("Error sending email:", e)
            return False
        print("Email sent successfully")
        return True
