from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from billing.models import Invoice
from .models import (
    SSLCertificateOrder,
    DomainOrder,
    HostingAccount,
    HostingOrder,
    HostingPackage,
)
from .namecheap import (
    purchase_ssl_certificate,
    create_domain_transfer,
    check_domain_availability,
    get_tld_register_price_usd,
    get_tld_transfer_price_usd,
    get_ssl_price_usd,
    usd_to_mwk,
    get_tld_renew_price_usd,
    get_dns_records,
    set_dns_records,
    get_email_forwarding, 
    set_email_forwarding
)

DEFAULT_TLDS = [".com", ".net", ".org", ".co", ".xyz"]


@login_required
def transfer_domain(request):
    if request.method != "POST":
        return redirect("hosting:dashboard")

    domain_name = request.POST.get("domain_name", "").strip().lower()
    epp_code = request.POST.get("epp_code", "").strip()

    if not domain_name or not epp_code:
        messages.error(request, "Please enter both your domain name and EPP / Auth code.")
        return redirect(f"{reverse('hosting:dashboard')}#transfer")

    try:
        res = create_domain_transfer(domain_name=domain_name, epp_code=epp_code, years=1)
        messages.success(
            request,
            f"Transfer initiated for {domain_name} (Transfer ID: {res['transfer_id']}). Transfers typically take 5–7 days to complete.",
        )
    except Exception as exc:
        messages.error(request, f"Could not start transfer: {exc}")

    return redirect(f"{reverse('hosting:dashboard')}#transfer")


@login_required
def manage_dns(request, domain_id):
    domain_order = get_object_or_404(
        DomainOrder, pk=domain_id, customer=request.user, status="active"
    )

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            current_records = get_dns_records(domain_order.domain_name)

            if action == "add":
                current_records.append({
                    "type": request.POST.get("type", "A").upper(),
                    "name": request.POST.get("name", "@").strip(),
                    "address": request.POST.get("address", "").strip(),
                    "ttl": request.POST.get("ttl", "1800").strip(),
                    "mx_pref": request.POST.get("mx_pref", "").strip(),
                })
                set_dns_records(domain_order.domain_name, current_records)
                messages.success(request, "DNS record added.")

            elif action == "delete":
                idx = int(request.POST.get("index", -1))
                if 0 <= idx < len(current_records):
                    current_records.pop(idx)
                    set_dns_records(domain_order.domain_name, current_records)
                    messages.success(request, "DNS record deleted.")
        except Exception as exc:
            messages.error(request, f"DNS update failed: {exc}")

        return redirect("hosting:manage_dns", domain_id=domain_order.pk)

    try:
        records = get_dns_records(domain_order.domain_name)
    except Exception as exc:
        records = []
        messages.error(request, f"Could not load DNS records: {exc}")

    return render(
        request,
        "hosting/manage_dns.html",
        {"domain_order": domain_order, "records": records},
    )


@login_required
def domain_order(request):
    domain = request.GET.get("domain", "").strip().lower()
    if not domain or "." not in domain:
        messages.error(request, "Please select a valid domain name first.")
        return redirect("hosting:domain_search")

    tld = domain.split(".")[-1]
    usd_price = get_tld_register_price_usd(tld)
    mwk_price = usd_to_mwk(usd_price) if usd_price else None

    if request.method == "POST":
        if not mwk_price:
            messages.error(request, "Could not fetch pricing for this domain. Please try again.")
            return redirect("hosting:domain_search")

        invoice = Invoice.objects.create(
            customer=request.user,
            description=f"Domain Registration (1 Year) — {domain}",
            amount_mwk=mwk_price,
            due_date=(timezone.now() + timedelta(days=3)).date(),
            status="unpaid",
        )
        DomainOrder.objects.create(
            customer=request.user,
            domain_name=domain,
            invoice=invoice,
            years=1,
            status="pending_payment",
        )
        messages.success(
            request,
            f"Domain order created for {domain}! Complete payment on Invoice {invoice.invoice_number}."
        )
        return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)

    return render(
        request,
        "hosting/domain_order.html",
        {
            "domain": domain,
            "price_usd": usd_price,
            "price_mwk": mwk_price,
        },
    )


def domain_search(request):
    raw_query = request.GET.get("q", "").strip().lower()
    results = []
    error = None

    if raw_query:
        cleaned = (
            raw_query.replace("https://", "")
            .replace("http://", "")
            .split("/")[0]
            .strip()
        )
        base_name = cleaned.split(".")[0].strip()

        if base_name:
            candidates = []
            if "." in cleaned:
                candidates.append(cleaned)
            for tld in DEFAULT_TLDS:
                candidate = f"{base_name}{tld}"
                if candidate not in candidates:
                    candidates.append(candidate)

            try:
                results = check_domain_availability(candidates)
                for item in results:
                    if item["available"]:
                        tld = item["domain"].split(".")[-1]
                        usd_price = get_tld_register_price_usd(tld)
                        item["price_usd"] = usd_price
                        item["price_mwk"] = usd_to_mwk(usd_price) if usd_price else None
            except Exception as exc:
                error = str(exc)

    return render(
        request,
        "hosting/domain_search.html",
        {"query": raw_query, "results": results, "error": error},
    )


def package_list(request):
    packages = HostingPackage.objects.filter(is_active=True)
    return render(request, "hosting/packages.html", {"packages": packages})


@login_required
def order_package(request, slug):
    package = get_object_or_404(HostingPackage, slug=slug, is_active=True)

    if request.method == "POST":
        billing_cycle = request.POST.get("billing_cycle", "monthly")
        domain_option = request.POST.get("domain_option", "existing")
        domain_name = request.POST.get("domain_name", "").strip().lower()
        project_source_url = request.POST.get("project_source_url", "").strip()

        if not domain_name:
            messages.error(request, "Please enter your domain name.")
            return render(request, "hosting/order.html", {"package": package})

        unit_price = (
            package.annual_price_mwk
            if billing_cycle == "annual"
            else package.monthly_price_mwk
        )

        # 1. Create Order (with snapshot price)
        order = HostingOrder.objects.create(
            customer=request.user,
            package=package,
            billing_cycle=billing_cycle,
            domain_option=domain_option,
            domain_name=domain_name,
            project_source_url=project_source_url,
            unit_price_mwk=unit_price,
            status="pending_payment",
        )

        # 2. Create Hosting Account record (pending activation)
        HostingAccount.objects.create(
            customer=request.user,
            order=order,
            package=package,
            domain_name=domain_name,
            status="pending_activation",
        )

        # 3. Generate immutable MWK Invoice
        invoice = Invoice.objects.create(
            customer=request.user,
            order=order,
            description=f"{package.name} ({billing_cycle.title()}) — {domain_name}",
            amount_mwk=unit_price,
            due_date=(timezone.now() + timedelta(days=7)).date(),
            status="unpaid",
        )

        messages.success(
            request,
            f"Order {order.order_number} created! Complete payment on Invoice {invoice.invoice_number}."
        )
        return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)

    return render(request, "hosting/order.html", {"package": package})


@login_required
def customer_dashboard(request):
    accounts = (
        HostingAccount.objects.filter(customer=request.user)
        .select_related("package", "order")
        .order_by("-updated_at")
    )

    orders = (
        HostingOrder.objects.filter(customer=request.user)
        .select_related("package")
        .order_by("-created_at")
    )
    invoices = (
        Invoice.objects.filter(customer=request.user)
        .select_related("order", "order__package")
        .order_by("-created_at")
    )

    domain_orders = DomainOrder.objects.filter(customer=request.user).select_related("invoice")
    for d in domain_orders:
        if d.status == "active" and "." in d.domain_name:
            tld = d.domain_name.split(".")[-1]
            renew_usd = get_tld_renew_price_usd(tld)
            d.renew_mwk = usd_to_mwk(renew_usd) if renew_usd else None
        else:
            d.renew_mwk = None

    ssl_orders = SSLCertificateOrder.objects.filter(customer=request.user)

    # Fetch cached MWK pricing for SSL Certificates
    ssl_options = [
        ("Standard SSL SSLcom", "Standard Single-Domain SSL"),
        ("Standard Wildcard SSL SSLcom", "Wildcard SSL (*.domain.com)"),
        ("SAN Certificate SSL SSLcom", "Multi-Domain (SAN) SSL"),
    ]
    ssl_pricing = []
    for code, label in ssl_options:
        usd_1 = get_ssl_price_usd(code, 1)
        mwk_1 = usd_to_mwk(usd_1) if usd_1 else None
        ssl_pricing.append({"code": code, "label": label, "mwk": mwk_1})

    # Fetch cached MWK pricing for .com domain transfer
    com_transfer_usd = get_tld_transfer_price_usd("com")
    com_transfer_mwk = usd_to_mwk(com_transfer_usd) if com_transfer_usd else None

    context = {
        "accounts": accounts,
        "orders": orders,
        "invoices": invoices,
        "domain_orders": domain_orders,
        "ssl_orders": ssl_orders,
        "ssl_pricing": ssl_pricing,
        "com_transfer_mwk": com_transfer_mwk,
        "active_count": accounts.filter(status="active").count(),
        "pending_orders_count": orders.filter(status__in=["pending_payment", "paid"]).count(),
        "unpaid_invoices_count": invoices.filter(status__in=["unpaid", "overdue"]).count(),
        "recent_invoices": invoices[:5],
    }
    return render(request, "hosting/dashboard.html", context)


@login_required
def order_ssl(request):
    if request.method != "POST":
        return redirect(f"{reverse('hosting:dashboard')}#ssl")

    domain_name = request.POST.get("domain_name", "").strip().lower()
    ssl_type = request.POST.get("ssl_type", "Standard SSL SSLcom")
    years = int(request.POST.get("years", 1))

    if not domain_name:
        messages.error(request, "Please enter the domain name for your SSL certificate.")
        return redirect(f"{reverse('hosting:dashboard')}#ssl")

    ssl_order = SSLCertificateOrder.objects.create(
        customer=request.user,
        domain_name=domain_name,
        ssl_type=ssl_type,
        years=years,
        status="pending_activation",
    )

    try:
        res = purchase_ssl_certificate(ssl_type=ssl_type, years=years)
        ssl_order.namecheap_order_id = res.get("order_id", "")
        ssl_order.certificate_id = res.get("certificate_id", "")
        ssl_order.save(update_fields=["namecheap_order_id", "certificate_id"])
        messages.success(
            request,
            f"SSL certificate ordered for {domain_name} (ID: {ssl_order.certificate_id}). Next step: activate it with your CSR.",
        )
    except Exception as exc:
        ssl_order.status = "failed"
        ssl_order.error_message = str(exc)
        ssl_order.save(update_fields=["status", "error_message"])
        messages.success(
            request,
            f"SSL order received for {domain_name}! Our team is finalizing it for you.",
        )

    return redirect(f"{reverse('hosting:dashboard')}#ssl")


@login_required
def renew_domain_view(request, domain_id):
    domain_order = get_object_or_404(
        DomainOrder, pk=domain_id, customer=request.user
    )
    tld = domain_order.domain_name.split(".")[-1]
    renew_usd = get_tld_renew_price_usd(tld)
    mwk_price = usd_to_mwk(renew_usd) if renew_usd else None

    if not mwk_price:
        messages.error(
            request,
            f"Could not fetch live renewal pricing for {domain_order.domain_name}. Please try again.",
        )
        return redirect("hosting:dashboard")

    invoice = Invoice.objects.create(
        customer=request.user,
        description=f"Domain Renewal (1 Year) — {domain_order.domain_name}",
        amount_mwk=mwk_price,
        due_date=(timezone.now() + timedelta(days=3)).date(),
        status="unpaid",
    )
    messages.success(
        request,
        f"Renewal invoice {invoice.invoice_number} created for {domain_order.domain_name} (MK {mwk_price:,.0f}).",
    )
    return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)


@login_required
def renew_hosting_view(request, account_id):
    account = get_object_or_404(
        HostingAccount, pk=account_id, customer=request.user
    )
    cycle = request.GET.get("cycle", "annual")
    amount_mwk = (
        account.package.annual_price_mwk
        if cycle == "annual"
        else account.package.monthly_price_mwk
    )

    invoice = Invoice.objects.create(
        customer=request.user,
        order=account.order,
        description=f"Hosting Renewal ({cycle.title()}) — {account.domain_name}",
        amount_mwk=amount_mwk,
        due_date=(timezone.now() + timedelta(days=7)).date(),
        status="unpaid",
    )
    messages.success(
        request,
        f"Hosting renewal invoice {invoice.invoice_number} created for {account.domain_name} (MK {amount_mwk:,.0f}).",
    )
    return redirect("billing:invoice_detail", invoice_number=invoice.invoice_number)


@login_required
def manage_email_forwarding(request, domain_id):
    domain_order = get_object_or_404(
        DomainOrder, pk=domain_id, customer=request.user, status="active"
    )

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            current_forwards = get_email_forwarding(domain_order.domain_name)

            if action == "add":
                mailbox = request.POST.get("mailbox", "").strip().lower().split("@")[0]
                forward_to = request.POST.get("forward_to", "").strip().lower()

                if not mailbox or not forward_to or "@" not in forward_to:
                    messages.error(request, "Please enter a valid prefix and destination email address.")
                    return redirect("hosting:manage_email_forwarding", domain_id=domain_order.pk)

                # Avoid duplicate mailbox entries
                current_forwards = [f for f in current_forwards if f["mailbox"].lower() != mailbox]
                current_forwards.append({"mailbox": mailbox, "forward_to": forward_to})
                set_email_forwarding(domain_order.domain_name, current_forwards)
                messages.success(
                    request,
                    f"Forwarder added: {mailbox}@{domain_order.domain_name} → {forward_to}",
                )

            elif action == "delete":
                idx = int(request.POST.get("index", -1))
                if 0 <= idx < len(current_forwards):
                    removed = current_forwards.pop(idx)
                    set_email_forwarding(domain_order.domain_name, current_forwards)
                    messages.success(
                        request,
                        f"Removed forwarder: {removed['mailbox']}@{domain_order.domain_name}",
                    )
        except Exception as exc:
            messages.error(request, f"Email forwarding update failed: {exc}")

        return redirect("hosting:manage_email_forwarding", domain_id=domain_order.pk)

    try:
        forwards = get_email_forwarding(domain_order.domain_name)
    except Exception as exc:
        forwards = []
        messages.error(request, f"Could not load email forwarding rules: {exc}")

    return render(
        request,
        "hosting/manage_email_forwarding.html",
        {"domain_order": domain_order, "forwards": forwards},
    )