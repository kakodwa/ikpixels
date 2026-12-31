from django.conf import settings
from django.db import models
import uuid


class CreditPackage(models.Model):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(unique=True)
    price_mwk = models.DecimalField(max_digits=12, decimal_places=2)
    credits = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "price_mwk"]

    def __str__(self):
        return f"{self.name} — {self.credits} credits (MK {self.price_mwk:,.0f})"


class CreditWallet(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="credit_wallet"
    )
    balance = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} — {self.balance} credits"


class CreditTransaction(models.Model):
    TX_TYPES = [
        ("purchase", "Credit Purchase"),
        ("debit", "Video Generation Debit"),
        ("refund", "Failed Generation Refund"),
        ("admin_adjust", "Admin Adjustment"),
    ]

    wallet = models.ForeignKey(CreditWallet, on_delete=models.CASCADE, related_name="transactions")
    tx_type = models.CharField(max_length=20, choices=TX_TYPES)
    amount = models.IntegerField(help_text="Positive for credit/refund, negative for debit")
    balance_after = models.PositiveIntegerField()
    reference = models.CharField(max_length=120, unique=True, help_text="Prevents duplicate processing")
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.wallet.user.username} | {self.tx_type} | {self.amount}"


class CreditPurchase(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending Payment"),
        ("paid", "Paid & Credited"),
        ("failed", "Failed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="credit_purchases",
    )
   
    invoice = models.OneToOneField(
        "billing.Invoice",
        on_delete=models.CASCADE,
        related_name="credit_purchase",
        null=True,
        blank=True,
        )

    package = models.ForeignKey(CreditPackage, on_delete=models.PROTECT)
    credits_to_add = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        invoice_number = (self.invoice.invoice_number if self.invoice else "No invoice")
        return f"{invoice_number} — {self.user.username} ({self.credits_to_add} credits)"