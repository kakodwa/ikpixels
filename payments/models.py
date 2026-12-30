from django.db import models
from billing.models import Invoice


class PaymentTransaction(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("success", "Success"),
        ("failed", "Failed"),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="transactions")
    tx_ref = models.CharField(max_length=120, unique=True)  # Prevents duplicate processing
    provider_ref = models.CharField(max_length=120, blank=True)
    amount_mwk = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default="MWK")
    payment_method = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.tx_ref} — {self.invoice.invoice_number} ({self.status})"