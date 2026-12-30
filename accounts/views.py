# accounts/views.py
from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.decorators import login_required
from .forms import CustomerRegisterForm, CustomerProfileForm

@login_required
def profile_view(request):
    if request.method == "POST":
        form = CustomerProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
    else:
        form = CustomerProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {"form": form})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("hosting:dashboard")

    next_url = request.GET.get("next") or request.POST.get("next") or ""

    if request.method == "POST":
        form = CustomerRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created! Welcome to IKPixels Hosting.")

            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}
            ):
                return redirect(next_url)
            return redirect("hosting:dashboard")
    else:
        form = CustomerRegisterForm()

    return render(request, "accounts/register.html", {"form": form, "next": next_url})