from django.db import transaction
from .models import CreditWallet, CreditTransaction


class InsufficientCreditsError(Exception):
    pass


def deduct_credits(user, amount, reference, description):
    with transaction.atomic():
        wallet, _ = CreditWallet.objects.select_for_update().get_or_create(user=user)
        if CreditTransaction.objects.filter(reference=reference).exists():
            return wallet  # Idempotent: already processed
        if wallet.balance < amount:
            raise InsufficientCreditsError(
                f"Insufficient credits. You have {wallet.balance}, need {amount}."
            )
        wallet.balance -= amount
        wallet.save(update_fields=["balance", "updated_at"])
        CreditTransaction.objects.create(
            wallet=wallet,
            tx_type="debit",
            amount=-amount,
            balance_after=wallet.balance,
            reference=reference,
            description=description,
        )
        return wallet


def add_credits(user, amount, reference, description, tx_type="purchase"):
    with transaction.atomic():
        wallet, _ = CreditWallet.objects.select_for_update().get_or_create(user=user)
        if CreditTransaction.objects.filter(reference=reference).exists():
            return wallet  # Idempotent: never double-credit
        wallet.balance += amount
        wallet.save(update_fields=["balance", "updated_at"])
        CreditTransaction.objects.create(
            wallet=wallet,
            tx_type=tx_type,
            amount=amount,
            balance_after=wallet.balance,
            reference=reference,
            description=description,
        )
        return wallet