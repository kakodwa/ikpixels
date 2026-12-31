import hmac
import hashlib
import json
import uuid
from datetime import timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from billing.models import Invoice
from hosting.models import DomainOrder
from hosting.namecheap import get_namecheap_balance, register_domain, renew_domain
from hosting.whm import provision_hosting_account
from .models import PaymentTransaction
from .services import verify_paychangu_transaction

MIN_NAMECHEAP_BALANCE_USD = Decimal("15.00")


def send_payment_received_email(
    invoice,
    domain_name=None,
    is_active=False,
    low_balance=False,
    action_label="Registration",
):
    """Sends a reassuring confirmation email right after payment is verified."""
    customer_name = invoice.customer.first_name or invoice.customer.username
    subject = f"Payment Received — Invoice {invoice.invoice_number} (IKPixels)"

    if domain_name:
        if is_active:
            status_line = (
                f"Status: Active — Your {action_label.lower()} for {domain_name} "
                "is complete and ready to use."
            )
        elif low_balance:
            status_line = (
                f"Status: Payment Received — Please give us about 10 minutes while we "
                f"finalize your domain {action_label.lower()}."
            )
        else:
            status_line = (
                f"Status: Payment Received — Finalizing {action_label} "
                "(usually within 1–2 hours)."
            )
        body = (
            f"Hello {customer_name},\n\n"
            f"We have received your payment of MK {invoice.amount_mwk:,.0f} for {domain_name}.\n\n"
            f"{status_line}\n"
            f"Invoice #: {invoice.invoice_number}\n\n"
            "If for any reason your order cannot be completed, you are covered by our "
            "100% refund guarantee.\n\n"
            "You can track your status anytime in your IKPixels Dashboard.\n\n"
            "Thank you for choosing IKPixels!"
        )
    else:
        body = (
            f"Hello {customer_name},\n\n"
            f"We have received your payment of MK {invoice.amount_mwk:,.0f}.\n\n"
            "Status: Payment Received — Queued for Activation.\n"
            f"Invoice #: {invoice.invoice_number}\n\n"
            "You can track your order anytime in your IKPixels Dashboard.\n\n"
            "Thank you for choosing IKPixels!"
        )

    send_mail(
        subject=subject,
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[invoice.customer.email],
        fail_silently=True,
    )


def fulfill_domain_order_if_any(invoice):
    """
    Checks Namecheap balance first. If low, marks order for quick manual follow-up
    instead of throwing INSUFFICIENTFUNDS, and alerts admin immediately.
    """
    domain_order = getattr(invoice, "domain_order", None)
    if not domain_order:
        return None

    with transaction.atomic():
        updated = (
            type(domain_order)
            .objects.filter(pk=domain_order.pk)
            .exclude(status__in=("active", "registering"))
            .update(status="registering")
        )
        if not updated:
            domain_order.refresh_from_db()
            return domain_order

    try:
        balance = get_namecheap_balance()
        if balance < MIN_NAMECHEAP_BALANCE_USD:
            domain_order.status = "failed"
            domain_order.error_message = (
                f"Low Namecheap balance (${balance}). Top up and retry registration."
            )
            domain_order.save(update_fields=["status", "error_message"])
            domain_order._low_balance = True

            send_mail(
                subject=f"ACTION NEEDED: Top up Namecheap for {domain_order.domain_name}",
                message=(
                    f"Customer paid invoice {invoice.invoice_number} for {domain_order.domain_name}.\n"
                    f"Current Namecheap balance: ${balance} (minimum: ${MIN_NAMECHEAP_BALANCE_USD}).\n"
                    "Top up your Namecheap wallet and retry registration in Django Admin."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=True,
            )
            return domain_order

        res = register_domain(
            domain_name=domain_order.domain_name,
            years=domain_order.years,
            customer=domain_order.customer,
        )
        now = timezone.now()
        domain_order.status = "active"
        domain_order.namecheap_order_id = res.get("order_id", "")
        domain_order.registered_at = now
        domain_order.expires_at = now + timedelta(days=365 * domain_order.years)
        domain_order.error_message = ""
        domain_order.save()
    except Exception as exc:
        domain_order.status = "failed"
        domain_order.error_message = str(exc)
        domain_order.save(update_fields=["status", "error_message"])

    return domain_order


def fulfill_domain_renewal_if_any(invoice):
    """
    Handles 'Domain Renewal (1 Year) — example.com' invoices created by renew_domain_view.
    """
    desc = invoice.description or ""
    if not desc.startswith("Domain Renewal") or "—" not in desc:
        return None

    domain_name = desc.split("—", 1)[-1].strip().lower()
    domain_order = DomainOrder.objects.filter(
        customer=invoice.customer, domain_name=domain_name
    ).first()
    if not domain_order:
        return None

    try:
        balance = get_namecheap_balance()
        if balance < MIN_NAMECHEAP_BALANCE_USD:
            domain_order._low_balance = True
            send_mail(
                subject=f"ACTION NEEDED: Top up Namecheap to renew {domain_name}",
                message=(
                    f"Customer paid renewal invoice {invoice.invoice_number} for {domain_name}.\n"
                    f"Current Namecheap balance: ${balance} (minimum: ${MIN_NAMECHEAP_BALANCE_USD}).\n"
                    "Top up your Namecheap wallet and renew manually."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=True,
            )
            return {"domain_name": domain_name, "active": False, "low_balance": True}

        renew_domain(domain_name=domain_name, years=1)
        now = timezone.now()
        base_date = (
            domain_order.expires_at
            if domain_order.expires_at and domain_order.expires_at > now
            else now
        )
        domain_order.expires_at = base_date + timedelta(days=365)
        domain_order.status = "active"
        domain_order.save(update_fields=["expires_at", "status"])
        return {"domain_name": domain_name, "active": True, "low_balance": False}
    except Exception as exc:
        domain_order.error_message = f"Renewal failed: {exc}"
        domain_order.save(update_fields=["error_message"])
        return {"domain_name": domain_name, "active": False, "low_balance": False}


def fulfill_hosting_if_any(invoice):
    """
    Provisions a new HostingAccount (respecting HOSTING_SANDBOX_MODE) or extends
    expires_at for a Hosting Renewal invoice.
    """
    order = invoice.order
    if not order:
        return None

    hosting_account = getattr(order, "hosting_account", None)
    if not hosting_account:
        return None

    desc = invoice.description or ""
    today = timezone.now().date()

    # Hosting Renewal
    if desc.startswith("Hosting Renewal"):
        days = 365 if "annual" in desc.lower() else 30
        base_date = (
            hosting_account.expires_at
            if hosting_account.expires_at and hosting_account.expires_at > today
            else today
        )
        hosting_account.expires_at = base_date + timedelta(days=days)
        hosting_account.status = "active"
        hosting_account.save(update_fields=["expires_at", "status"])
        return {
            "domain_name": hosting_account.domain_name,
            "active": True,
            "is_renewal": True,
        }

    # New Hosting Order (only provision if not already active)
    if hosting_account.status != "active":
        try:
            provision_hosting_account(hosting_account)
            return {
                "domain_name": hosting_account.domain_name,
                "active": True,
                "is_renewal": False,
            }
        except Exception as exc:
            send_mail(
                subject=f"ACTION NEEDED: Hosting provisioning failed for {hosting_account.domain_name}",
                message=(
                    f"Invoice {invoice.invoice_number} was paid, but WHM provisioning failed:\n{exc}"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=True,
            )
            return {
                "domain_name": hosting_account.domain_name,
                "active": False,
                "is_renewal": False,
            }

    return {
        "domain_name": hosting_account.domain_name,
        "active": True,
        "is_renewal": False,
    }


def fulfill_credit_purchase_if_any(invoice):
    """Credits the user's AI video wallet once their PayChangu invoice is paid."""
    credit_purchase = getattr(invoice, "credit_purchase", None)
    if not credit_purchase:
        return None

    if credit_purchase.status != "paid":
        from wallet.services import add_credits

        add_credits(
            user=credit_purchase.user,
            amount=credit_purchase.credits_to_add,
            reference=invoice.invoice_number,
            description=f"Purchased {credit_purchase.package.name} ({credit_purchase.credits_to_add} credits)",
            tx_type="purchase",
        )
        credit_purchase.status = "paid"
        credit_purchase.paid_at = timezone.now()
        credit_purchase.save(update_fields=["status", "paid_at"])

    return {
        "package_name": credit_purchase.package.name,
        "credits": credit_purchase.credits_to_add,
    }


def _process_paid_invoice(invoice):
    """Unified fulfillment dispatcher called by both payment_return and webhook."""
    # 1. New Domain Registration
    domain_order = fulfill_domain_order_if_any(invoice)
    if domain_order:
        is_low_balance = getattr(domain_order, "_low_balance", False)
        send_payment_received_email(
            invoice,
            domain_name=domain_order.domain_name,
            is_active=(domain_order.status == "active"),
            low_balance=is_low_balance,
            action_label="Registration",
        )
        return ("domain_new", domain_order.domain_name, domain_order.status == "active", is_low_balance)

    # 2. Domain Renewal
    renewal_res = fulfill_domain_renewal_if_any(invoice)
    if renewal_res:
        send_payment_received_email(
            invoice,
            domain_name=renewal_res["domain_name"],
            is_active=renewal_res["active"],
            low_balance=renewal_res["low_balance"],
            action_label="Renewal",
        )
        return ("domain_renewal", renewal_res["domain_name"], renewal_res["active"], renewal_res["low_balance"])

    # 3. Hosting Provisioning or Renewal
    hosting_res = fulfill_hosting_if_any(invoice)
    if hosting_res:
        label = "Hosting Renewal" if hosting_res["is_renewal"] else "Hosting Activation"
        send_payment_received_email(
            invoice,
            domain_name=hosting_res["domain_name"],
            is_active=hosting_res["active"],
            low_balance=False,
            action_label=label,
        )
        return ("hosting", hosting_res["domain_name"], hosting_res["active"], False)

    # 3b. AI Video Credit Purchase
    credit_res = fulfill_credit_purchase_if_any(invoice)
    if credit_res:
        send_payment_received_email(invoice)
        return ("credits", f"{credit_res['credits']} credits", True, False)

    # 4. Fallback
    send_payment_received_email(invoice)
    return ("other", None, False, False)


@login_required
def initiate_payment(request, invoice_number):
    invoice = get_object_or_404(
        Invoice, invoice_number=invoice_number, customer=request.user
    )

    if invoice.status == "paid":
        messages.info(request, "This invoice has already been paid.")
        return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)

    tx_ref = f"IKP-{invoice.invoice_number}-{uuid.uuid4().hex[:6].upper()}"
    PaymentTransaction.objects.create(
        invoice=invoice,
        tx_ref=tx_ref,
        amount_mwk=invoice.amount_mwk,
        currency="MWK",
        status="pending",
    )

    callback_url = request.build_absolute_uri(reverse("payments:webhook"))
    return_url = request.build_absolute_uri(
        reverse("payments:return", kwargs={"tx_ref": tx_ref})
    )

    if settings.DEBUG and getattr(settings, "PAYCHANGU_MOCK", False):
        messages.info(request, "Mock payment mode active: simulating checkout redirect.")
        return redirect(return_url)

    is_domain_order = hasattr(invoice, "domain_order") or (invoice.description or "").startswith("Domain Renewal")
    is_credit_order = hasattr(invoice, "credit_purchase")

    if is_credit_order:
        checkout_title = "IKPixels AI Video Credits"
    elif is_domain_order:
        checkout_title = "IKPixels Domain Service"
    else:
        checkout_title = "IKPixels Web Hosting"

    payload = {
        "amount": str(invoice.amount_mwk),
        "currency": "MWK",
        "email": request.user.email,
        "first_name": request.user.first_name or request.user.username,
        "last_name": request.user.last_name or "Customer",
        "callback_url": callback_url,
        "return_url": return_url,
        "tx_ref": tx_ref,
        "customization": {
            "title": checkout_title,
            "description": invoice.description,
        },
    }

    headers = {
        "Authorization": f"Bearer {settings.PAYCHANGU_SECRET_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    base_url = settings.PAYCHANGU_BASE_URL.rstrip("/")

    try:
        resp = requests.post(
            f"{base_url}/payment",
            json=payload,
            headers=headers,
            timeout=(15, 45),
        )
        data = resp.json() if resp.content else {}
        checkout_url = (data.get("data") or {}).get("checkout_url")
        if resp.status_code in (200, 201) and checkout_url:
            return redirect(checkout_url)

        error_msg = data.get("message") or f"HTTP {resp.status_code}"
        messages.error(request, f"PayChangu error: {error_msg}")
    except (requests.RequestException, ValueError) as exc:
        messages.error(request, f"Could not connect to PayChangu: {exc}")

    return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)


def payment_return(request, tx_ref):
    """Browser return URL: always verifies server-side before marking paid."""
    verified = verify_paychangu_transaction(tx_ref)
    if verified:
        tx = (
            PaymentTransaction.objects.select_related("invoice__customer", "invoice__order")
            .filter(tx_ref=tx_ref)
            .first()
        )
        if tx and tx.invoice.status == "paid":
            kind, domain_name, is_active, is_low_balance = _process_paid_invoice(tx.invoice)
            if kind in ("domain_new", "domain_renewal"):
                if is_active:
                    action_word = "renewed" if kind == "domain_renewal" else "active"
                    messages.success(
                        request,
                        f"Payment verified! Your domain {domain_name} is now {action_word}.",
                    )
                elif is_low_balance:
                    messages.success(
                        request,
                        f"Payment received for {domain_name}! Please give us about 10 minutes while we finalize it. You are covered by our 100% refund guarantee.",
                    )
                else:
                    messages.success(
                        request,
                        f"Payment received for {domain_name}! Our team is finalizing it (usually within 1–2 hours).",
                    )
            elif kind == "hosting":
                if is_active:
                    messages.success(
                        request,
                        f"Payment verified! Your hosting for {domain_name} is now active.",
                    )
                else:
                    messages.success(
                        request,
                        f"Payment received for {domain_name}! Our team is finalizing your hosting activation.",
                    )
            elif kind == "credits":
                messages.success(
                    request,
                    f"Payment verified! {domain_name} have been added to your AI Video wallet.",
                )
                return redirect("wallet:credits")
            else:
                messages.success(
                    request,
                    "Payment received! Your invoice is marked PAID and queued for activation.",
                )
        else:
            messages.success(request, "Payment verified!")
    else:
        messages.warning(
            request,
            "We are still confirming your payment with PayChangu. Please refresh in a moment.",
        )
    return redirect("hosting:dashboard")


@csrf_exempt
def paychangu_webhook(request):
    """Server-to-server webhook endpoint configured in PayChangu Dashboard."""
    if request.method != "POST":
        return HttpResponse(status=405)

    webhook_secret = getattr(settings, "PAYCHANGU_WEBHOOK_SECRET", "")
    if not webhook_secret and not settings.DEBUG:
        return JsonResponse({"error": "Webhook secret not configured"}, status=500)

    signature = request.headers.get("Signature", "")

    if webhook_secret:
        expected = hmac.new(
            webhook_secret.encode("utf-8"),
            request.body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return JsonResponse({"error": "Invalid signature"}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    tx_ref = payload.get("tx_ref") or (payload.get("data") or {}).get("tx_ref")
    if tx_ref:
        verified = verify_paychangu_transaction(tx_ref)
        if verified:
            tx = (
                PaymentTransaction.objects.select_related("invoice__customer", "invoice__order")
                .filter(tx_ref=tx_ref)
                .first()
            )
            if tx and tx.invoice.status == "paid":
                _process_paid_invoice(tx.invoice)

    return JsonResponse({"status": "ok"}, status=200)