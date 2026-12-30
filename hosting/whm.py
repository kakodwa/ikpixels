import logging
import re
import secrets
import string
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


def _generate_cpanel_username(domain_name: str) -> str:
    """Generates a valid 8-character lowercase cPanel username from a domain."""
    clean = re.sub(r"[^a-z0-9]", "", domain_name.split(".")[0].lower())
    base = (clean[:6] or "ikuser")
    if base[0].isdigit():
        base = "u" + base[:5]
    suffix = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(2))
    return f"{base}{suffix}"[:8]


def _generate_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def provision_hosting_account(hosting_account) -> dict:
    """
    Provisions a HostingAccount on WHM/cPanel, or simulates it cleanly when
    settings.HOSTING_SANDBOX_MODE is True.
    """
    domain_name = hosting_account.domain_name.strip().lower()
    order = hosting_account.order
    package = hosting_account.package
    customer = hosting_account.customer

    username = hosting_account.cpanel_username or _generate_cpanel_username(domain_name)
    password = _generate_password()
    whm_plan = package.whm_package_name or package.slug

    # Duration from the order's billing cycle
    days = 365 if order.billing_cycle == "annual" else 30
    now = timezone.now()
    new_expiry = (now + timedelta(days=days)).date()

    # ── SANDBOX / DRY-RUN MODE ────────────────────────────────────────────
    if getattr(settings, "HOSTING_SANDBOX_MODE", True):
        logger.info(
            "[HOSTING SANDBOX] Simulated WHM createacct for %s (user=%s, plan=%s, cycle=%s)",
            domain_name,
            username,
            whm_plan,
            order.billing_cycle,
        )
        hosting_account.provider = "whm_sandbox"
        hosting_account.cpanel_username = username
        hosting_account.server_label = "IKPixels Sandbox Server"
        hosting_account.access_instructions = (
            f"[SANDBOX MODE — No live server created]\n"
            f"cPanel URL: https://{domain_name}:2083\n"
            f"Username: {username}\n"
            f"Plan: {whm_plan}\n"
            f"Contact Email: {customer.email}"
        )
        hosting_account.status = "active"
        hosting_account.activated_at = now
        hosting_account.expires_at = new_expiry
        hosting_account.save()

        order.status = "active"
        order.save(update_fields=["status"])

        return {
            "success": True,
            "sandbox": True,
            "username": username,
            "expires_at": new_expiry,
        }

    # ── LIVE WHM API MODE ─────────────────────────────────────────────────
    if not all([settings.WHM_API_URL, settings.WHM_USERNAME, settings.WHM_API_TOKEN]):
        raise RuntimeError(
            "WHM credentials (WHM_API_URL, WHM_USERNAME, WHM_API_TOKEN) are missing in settings."
        )

    url = f"{settings.WHM_API_URL.rstrip('/')}/json-api/createacct"
    headers = {
        "Authorization": f"whm {settings.WHM_USERNAME}:{settings.WHM_API_TOKEN}"
    }
    params = {
        "api.version": 1,
        "username": username,
        "domain": domain_name,
        "password": password,
        "plan": whm_plan,
        "contactemail": customer.email or settings.DEFAULT_FROM_EMAIL,
    }

    resp = requests.get(url, headers=headers, params=params, timeout=(15, 60))
    resp.raise_for_status()
    data = resp.json()

    metadata = data.get("metadata", {})
    if metadata.get("result") != 1:
        reason = metadata.get("reason", "Unknown WHM error")
        raise RuntimeError(f"WHM provisioning failed for {domain_name}: {reason}")

    hosting_account.provider = "whm"
    hosting_account.cpanel_username = username
    hosting_account.server_label = "IKPixels Reseller WHM"
    hosting_account.access_instructions = (
        f"cPanel URL: https://{domain_name}:2083\n"
        f"Username: {username}\n"
        f"Password: {password}\n"
        f"Please change your password after your first login."
    )
    hosting_account.status = "active"
    hosting_account.activated_at = now
    hosting_account.expires_at = new_expiry
    hosting_account.save()

    order.status = "active"
    order.save(update_fields=["status"])

    return {
        "success": True,
        "sandbox": False,
        "username": username,
        "expires_at": new_expiry,
    }