import os
from django.utils import timezone
from email import message
from django.shortcuts import render,get_list_or_404, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from .forms import AcceptInviteForm, InviteForm
from .models import Invite,User
from .tasks import  Utils
from django.contrib import messages
from django.core.signing import Signer, BadSignature, SignatureExpired
from django.contrib.auth import authenticate, login,logout
from django.views.decorators.http import require_http_methods as required_methods




def is_superadmin(user):
    return user.role == "superadmin" or user.role == "hr" or user.is_superuser


@login_required
def dashboard(request):
    return render(request, 'dashboard.html')



@login_required
@user_passes_test(is_superadmin)
def invite_employee(request):
    if request.method == "POST":
        form = InviteForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            role = form.cleaned_data["role"]

            try:
                Invite.objects.get(email=email)
            except:
                invite = Invite.objects.create(
                    email=email,
                    invited_by=request.user,
                    role=role,
                )

                accept_url = invite.get_accept_url(request)
                Utils.email_sender.delay(
                    subject="You're invited to join our platform",
                    message=f"Please accept the invite by clicking the following link: {accept_url}",
                    from_email=os.environ.get('DEFAULT_FROM_EMAIL') if os.environ.get('DEFAULT_FROM_EMAIL') else 'noreply@example.com',
                    recipient_list=[email],
                    html_message="invite_template.html",
                    context={"accept_url": accept_url}
                )
                # Logic to create and send invite goes here
                messages.success(request, f"Invitation sent to {email}")
                form = InviteForm()
                return render(request, 'invite.html', {'form': form})

            messages.warning(request,f"Inviation is already sent to the this email")
            form = InviteForm()
            return render(request, 'invite.html', {'form': form})
        else:
            messages.error(request, "Failed to send invitation.")
            form = InviteForm()
            return render(request, 'invite.html', {'form': form})
    else:
        form = InviteForm()
    return render(request, 'invite.html', {'form': form})


def accept_invite(request, token):
    singer = Signer()
    try:
        unsigned = singer.unsign(token)
    except BadSignature:
        messages.error(request, "Invalid or expired invite token.")
        return render(request, 'accept_invite.html', {'valid': False})

    invite = get_object_or_404(Invite, token=token, accepted=False)

    existing_user = User.objects.filter(email=invite.email).first()
    if existing_user:
        existing_user.role = invite.role
        existing_user.save()
        invite.accepted = True
        invite.accepted_at = timezone.now()
        invite.save()
        

        messages.info(request, "Your account already exists. The role has been updated based on the invitation.")
        return render(request, "invite_already_registered.html", {"email": invite.email})

    if request.method == "POST":
        form = AcceptInviteForm(request.POST)
        if form.is_valid():
            full_name = form.cleaned_data["full_name"]
            password = form.cleaned_data["password"]

            user = User.objects.create_user(
                email=invite.email,
                full_name=full_name,
                role=invite.role,
                password=password,
            )

            invite.accepted = True
            invite.accepted_at = timezone.now()
            invite.save()

            messages.success(request, "Your account has been created successfully. You can now log in.")
            # Redirect to login page or dashboard
            redirect('accounts:login')
    else:
        form = AcceptInviteForm()
    return render(request, "accept_invite.html", {"form": form, "valid": True})



def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        user = authenticate(request, email=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, "Logged in successfully.")
            return redirect("dashboard")
        else:
            messages.error(request, "Invalid email or password.")
        return redirect("landing-page")
    else:
        return redirect("landing-page")    
    

def logout_view(request):
    logout(request)
    return redirect('landing-page')
    
