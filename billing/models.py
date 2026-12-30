import uuid
from django.conf import settings
from django.db import models
from hosting.models import HostingOrder


class Invoice(models.Model):
    STATUS_CHOICES = [
        ("unpaid", "Unpaid"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("overdue", "Overdue"),
    ]

    invoice_number = models.CharField(max_length=32, unique=True, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="invoices"
    )
    order = models.ForeignKey(
    "hosting.HostingOrder",  # <-- replace with your actual model class name
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="invoices",)
    description = models.CharField(max_length=255)
    # Snapshot amount in MWK — never changes even if HostingPackage prices are updated
    amount_mwk = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="unpaid")
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = f"INV-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.invoice_number} — MK {self.amount_mwk:,.0f} ({self.get_status_display()})"