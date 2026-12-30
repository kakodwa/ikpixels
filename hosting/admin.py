# hosting/admin.py
from django.contrib import admin
from django.utils import timezone
from .models import HostingAccount, HostingOrder, HostingPackage


@admin.register(HostingPackage)
class HostingPackageAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "monthly_price_mwk",
        "annual_price_mwk",
        "storage_allowance",
        "website_allowance",
        "is_active",
        "display_order",
    )
    list_editable = ("is_active", "display_order")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "monthly_price_mwk")


@admin.register(HostingOrder)
class HostingOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "customer",
        "package",
        "domain_name",
        "billing_cycle",
        "unit_price_mwk",
        "status",
        "created_at",
    )
    list_filter = ("status", "billing_cycle", "domain_option", "package")
    search_fields = ("order_number", "domain_name", "customer__username", "customer__email")
    readonly_fields = ("order_number", "created_at")
    autocomplete_fields = ("customer", "package")
    date_hierarchy = "created_at"


@admin.register(HostingAccount)
class HostingAccountAdmin(admin.ModelAdmin):
    list_display = (
        "domain_name",
        "customer",
        "package",
        "server_label",
        "provider",
        "status",
        "activated_at",
        "expires_at",
    )
    list_filter = ("status", "provider", "server_label", "package")
    search_fields = (
        "domain_name",
        "cpanel_username",
        "customer__username",
        "customer__email",
        "order__order_number",
    )
    readonly_fields = ("updated_at",)
    autocomplete_fields = ("customer", "order", "package")
    actions = ["mark_active", "mark_suspended", "mark_expired"]

    @admin.action(description="Activate selected hosting accounts")
    def mark_active(self, request, queryset):
        queryset.update(status="active", activated_at=timezone.now())

    @admin.action(description="Suspend selected hosting accounts")
    def mark_suspended(self, request, queryset):
        queryset.update(status="suspended")

    @admin.action(description="Mark selected hosting accounts as expired")
    def mark_expired(self, request, queryset):
        queryset.update(status="expired")