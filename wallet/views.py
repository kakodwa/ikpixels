from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from billing.models import Invoice
from .models import CreditPackage, CreditPurchase, CreditWallet


@login_required
def credits_portal(request):
    wallet, _ = CreditWallet.objects.get_or_create(user=request.user)
    packages = CreditPackage.objects.filter(is_active=True)
    transactions = wallet.transactions.all()[:15]
    return render(
        request,
        "wallet/credits.html",
        {
            "wallet": wallet,
            "packages": packages,
            "transactions": transactions,
        },
    )


@login_required
def buy_credits(request, slug):
    if request.method != "POST":
        return redirect("wallet:credits")

    package = get_object_or_404(CreditPackage, slug=slug, is_active=True)
    invoice = Invoice.objects.create(
        customer=request.user,
        description=f"AI Video Credits — {package.name} ({package.credits} Credits)",
        amount_mwk=package.price_mwk,
        due_date=(timezone.now() + timedelta(days=2)).date(),
        status="unpaid",
    )
    CreditPurchase.objects.create(
        user=request.user,
        invoice=invoice,
        package=package,
        credits_to_add=package.credits,
    )
    # Reuse your existing PayChangu checkout view
    return redirect("payments:initiate", invoice_number=invoice.invoice_number)