from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.utils import timezone

from hosting.models import DomainOrder, HostingAccount  # adjust model name if needed

ALERT_DAYS = [30, 14, 7, 1]


class Command(BaseCommand):
    help = "Send expiration reminder emails for active domains and hosting accounts."

    def handle(self, *args, **options):
        today = timezone.now().date()
        sent_count = 0

        for days in ALERT_DAYS:
            target_date = today + timedelta(days=days)

            # 1. Domain expiration alerts
            expiring_domains = DomainOrder.objects.select_related("customer").filter(
                status="active",
                expires_at__date=target_date,
            )
            for domain in expiring_domains:
                customer = domain.customer
                send_mail(
                    subject=f"Action Required: {domain.domain_name} expires in {days} day{'s' if days != 1 else ''}",
                    message=(
                        f"Hello {customer.first_name or customer.username},\n\n"
                        f"This is a friendly reminder that your domain {domain.domain_name} "
                        f"will expire on {domain.expires_at:%d %b %Y} ({days} day{'s' if days != 1 else ''} remaining).\n\n"
                        "To avoid losing your domain or website downtime, please log in to your "
                        "IKPixels Dashboard to renew it before the expiration date.\n\n"
                        "Thank you for choosing IKPixels!"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[customer.email],
                    fail_silently=True,
                )
                sent_count += 1

            # 2. Hosting expiration alerts
            expiring_hosting = HostingAccount.objects.select_related("customer").filter(
                status="active",expires_at=target_date,)
            
            for account in expiring_hosting:
                customer = account.customer
                send_mail(
                    subject=f"Action Required: Hosting for {account.domain_name} expires in {days} day{'s' if days != 1 else ''}",
                    message=(
                        f"Hello {customer.first_name or customer.username},\n\n"
                        f"Your web hosting account for {account.domain_name} "
                        f"will expire on {account.expires_at:%d %b %Y} ({days} day{'s' if days != 1 else ''} remaining).\n\n"
                        "Please renew early through your IKPixels Dashboard so your website "
                        "and emails stay online without interruption.\n\n"
                        "Thank you for choosing IKPixels!"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[customer.email],
                    fail_silently=True,
                )
                sent_count += 1

        self.stdout.write(self.style.SUCCESS(f"Sent {sent_count} expiration reminder(s)."))