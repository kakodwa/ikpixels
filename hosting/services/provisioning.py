from django.conf import settings
from django.utils import timezone


class BaseProvisioningProvider:
    def create_account(self, hosting_account):
        raise NotImplementedError

    def suspend_account(self, hosting_account, reason=""):
        raise NotImplementedError

    def unsuspend_account(self, hosting_account):
        raise NotImplementedError


class ManualProvisioningProvider(BaseProvisioningProvider):
    """Initial Namecheap Stellar Plus workflow: admin activates in Django Admin."""
    def create_account(self, hosting_account):
        hosting_account.provider = "manual"
        hosting_account.status = "pending_activation"
        hosting_account.save(update_fields=["provider", "status", "updated_at"])
        return {"mode": "manual", "message": "Queued for admin activation."}

    def suspend_account(self, hosting_account, reason=""):
        hosting_account.status = "suspended"
        hosting_account.save(update_fields=["status", "updated_at"])
        return {"mode": "manual", "message": f"Marked suspended ({reason})."}

    def unsuspend_account(self, hosting_account):
        hosting_account.status = "active"
        hosting_account.activated_at = timezone.now()
        hosting_account.save(update_fields=["status", "activated_at", "updated_at"])
        return {"mode": "manual", "message": "Marked active."}


class WHMProvisioningProvider(BaseProvisioningProvider):
    """Drop-in placeholder for Namecheap Reseller Hosting WHM API."""
    def create_account(self, hosting_account):
        raise NotImplementedError("Connect WHM createacct API when upgrading to Reseller.")

    def suspend_account(self, hosting_account, reason=""):
        raise NotImplementedError("Connect WHM suspendacct API when upgrading to Reseller.")

    def unsuspend_account(self, hosting_account):
        raise NotImplementedError("Connect WHM unsuspendacct API when upgrading to Reseller.")


def get_provisioning_provider():
    if getattr(settings, "HOSTING_PROVIDER", "manual") == "whm":
        return WHMProvisioningProvider()
    return ManualProvisioningProvider()