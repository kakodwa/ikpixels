import logging
import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from payments.models import PaymentTransaction
from hosting.services.provisioning import get_provisioning_provider

logger = logging.getLogger(__name__)


def verify_paychangu_transaction(tx_ref: str) -> bool:
    if settings.DEBUG and getattr(settings, "PAYCHANGU_MOCK", False):
        data = {
            "status": "success",
            "data": {
                "status": "success",
                "reference": f"MOCK-{tx_ref}",
                "payment_method": "mock_local",
            },
        }
    else:
        headers = {
            "Authorization": f"Bearer {settings.PAYCHANGU_SECRET_KEY}",
            "Accept": "application/json",
        }
        base_url = settings.PAYCHANGU_BASE_URL.rstrip("/")
        url = f"{base_url}/verify-payment/{tx_ref}"

        try:
            resp = requests.get(url, headers=headers, timeout=(15, 45))
            if resp.status_code != 200:
                return False
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("PayChangu verification failed for %s: %s", tx_ref, exc)
            return False

    tx_data = data.get("data", {})
    if data.get("status") != "success" or tx_data.get("status") != "success":
        return False

    with transaction.atomic():
        tx = (
            PaymentTransaction.objects.select_for_update(of=("self",))
            .select_related("invoice__order")
            .get(tx_ref=tx_ref)
        )
        # Idempotency guard: ignore duplicate webhooks/callbacks
        if tx.status == "success":
            return True

        now = timezone.now()
        tx.status = "success"
        tx.provider_ref = str(tx_data.get("reference", ""))
        tx.payment_method = str(tx_data.get("payment_method", ""))
        tx.raw_response = data
        tx.verified_at = now
        tx.save()

        invoice = tx.invoice
        invoice.status = "paid"
        invoice.paid_at = now
        invoice.save(update_fields=["status", "paid_at"])

        order = invoice.order
        if order:
            order.status = "paid"
            order.save(update_fields=["status"])

            if hasattr(order, "hosting_account"):
                hosting_account = order.hosting_account
                transaction.on_commit(
                    lambda: get_provisioning_provider().create_account(hosting_account)
                )

    return True