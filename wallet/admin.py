from django.contrib import admin
from .models import CreditPackage, CreditWallet, CreditTransaction, CreditPurchase


@admin.register(CreditPurchase)
class CreditPurchaseAdmin(admin.ModelAdmin):
    list_display = ("invoice", "user", "package", "credits_to_add", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("invoice__invoice_number", "user__username")
    readonly_fields = ("created_at", "paid_at")


@admin.register(CreditPackage)
class CreditPackageAdmin(admin.ModelAdmin):
    list_display = ("name", "credits", "price_mwk", "is_active", "display_order")
    list_editable = ("is_active", "display_order")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "price_mwk")


@admin.register(CreditWallet)
class CreditWalletAdmin(admin.ModelAdmin):
    list_display = ("user", "balance", "updated_at")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("updated_at",)


@admin.register(CreditTransaction)
class CreditTransactionAdmin(admin.ModelAdmin):
    list_display = ("wallet", "tx_type", "amount", "balance_after", "reference", "created_at")
    list_filter = ("tx_type", "created_at")
    search_fields = ("wallet__user__username", "reference", "description")
    readonly_fields = ("wallet", "tx_type", "amount", "balance_after", "reference", "description", "created_at")