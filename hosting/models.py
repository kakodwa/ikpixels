import uuid
from django.conf import settings
from django.db import models


class SSLCertificateOrder(models.Model):
    STATUS_CHOICES = [
        ("pending_payment", "Pending Payment"),
        ("pending_activation", "Pending Activation"),
        ("active", "Active"),
        ("failed", "Finalizing"),
    ]

    SSL_TYPE_CHOICES = [
        ("Standard SSL SSLcom", "Standard Single-Domain SSL"),
        ("Standard Wildcard SSL SSLcom", "Wildcard SSL (*.domain.com)"),
        ("SAN Certificate SSL SSLcom", "Multi-Domain (SAN) SSL"),
    ]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ssl_orders",
    )
    domain_name = models.CharField(max_length=255)
    ssl_type = models.CharField(
        max_length=64,
        choices=SSL_TYPE_CHOICES,
        default="Standard SSL SSLcom",
    )
    years = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(
        max_length=32,
        choices=STATUS_CHOICES,
        default="pending_payment",
    )
    namecheap_order_id = models.CharField(max_length=64, blank=True)
    certificate_id = models.CharField(max_length=64, blank=True)
    error_message = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.domain_name} ({self.get_ssl_type_display()})"


from .namecheap import usd_to_mwk


class HostingPackage(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    monthly_price_usd = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Base monthly price in USD (e.g. from Namecheap). Auto-converts to MWK with profit margin on save.",
    )
    annual_price_usd = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Base annual price in USD (e.g. from Namecheap). Auto-converts to MWK with profit margin on save.",
    )
    monthly_price_mwk = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        blank=True,
        help_text="Auto-calculated from monthly_price_usd + profit margin if USD is set.",
    )
    annual_price_mwk = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        blank=True,
        help_text="Auto-calculated from annual_price_usd + profit margin if USD is set.",
    )
    storage_allowance = models.CharField(max_length=80)       # e.g., "5 GB SSD"
    website_allowance = models.CharField(max_length=80)       # e.g., "1 Website"
    email_allowance = models.CharField(max_length=80)         # e.g., "5 Email Accounts"
    database_allowance = models.CharField(max_length=80)      # e.g., "2 MySQL Databases"
    bandwidth_policy = models.CharField(max_length=120, default="Unmetered (Fair Use)")
    whm_package_name = models.CharField(max_length=100, blank=True, help_text="Used later for WHM API")
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "monthly_price_mwk"]

    def save(self, *args, **kwargs):
        if self.monthly_price_usd is not None:
            self.monthly_price_mwk = usd_to_mwk(self.monthly_price_usd)
        if self.annual_price_usd is not None:
            self.annual_price_mwk = usd_to_mwk(self.annual_price_usd)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} — MK {self.monthly_price_mwk:,.0f}/mo"


class HostingOrder(models.Model):
    BILLING_CYCLES = [
        ("monthly", "Monthly"),
        ("annual", "Annual"),
    ]
    DOMAIN_OPTIONS = [
        ("existing", "I already own a domain"),
        ("register", "Register a new domain for me"),
    ]
    STATUS_CHOICES = [
        ("pending_payment", "Pending Payment"),
        ("paid", "Paid — Pending Activation"),
        ("active", "Active"),
        ("cancelled", "Cancelled"),
    ]

    order_number = models.CharField(max_length=32, unique=True, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosting_orders"
    )
    package = models.ForeignKey(HostingPackage, on_delete=models.PROTECT)
    billing_cycle = models.CharField(max_length=20, choices=BILLING_CYCLES, default="monthly")
    domain_option = models.CharField(max_length=20, choices=DOMAIN_OPTIONS, default="existing")
    domain_name = models.CharField(max_length=255)
    project_source_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional: Git clone URL (GitHub/GitLab) or Google Drive/Dropbox link to project files."
    )
    # Snapshot price so future package price changes never affect past orders
    unit_price_mwk = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default="pending_payment")
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        if not self.unit_price_mwk:
            self.unit_price_mwk = (
                self.package.annual_price_mwk
                if self.billing_cycle == "annual"
                else self.package.monthly_price_mwk
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.order_number} — {self.domain_name} ({self.get_status_display()})"


class HostingAccount(models.Model):
    STATUS_CHOICES = [
        ("pending_activation", "Pending Activation"),
        ("active", "Active"),
        ("suspended", "Suspended"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
    ]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosting_accounts"
    )
    order = models.OneToOneField(HostingOrder, on_delete=models.PROTECT, related_name="hosting_account")
    package = models.ForeignKey(HostingPackage, on_delete=models.PROTECT)
    domain_name = models.CharField(max_length=255)
    provider = models.CharField(max_length=50, default="manual")  # "manual" or "whm"
    cpanel_username = models.CharField(max_length=64, blank=True)
    server_label = models.CharField(max_length=100, default="Namecheap Stellar Plus")
    access_instructions = models.TextField(blank=True, help_text="Shown only to the owning customer")
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default="pending_activation")
    activated_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.domain_name} ({self.get_status_display()})"

class DomainOrder(models.Model):
    STATUS_CHOICES = [
        ("pending_payment", "Pending Payment"),
        ("registering", "Registering"),
        ("active", "Active"),
        ("failed", "Failed"),
    ]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="domain_orders",
    )
    domain_name = models.CharField(max_length=255)
    invoice = models.OneToOneField(
        "billing.Invoice",
        on_delete=models.CASCADE,
        related_name="domain_order",
    )
    years = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending_payment",
    )
    namecheap_order_id = models.CharField(max_length=100, blank=True, default="")
    error_message = models.TextField(blank=True, default="")
    registered_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.domain_name} ({self.get_status_display()})"