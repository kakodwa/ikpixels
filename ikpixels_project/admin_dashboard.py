import logging
from datetime import timedelta
from django.contrib import admin
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
from django.utils import timezone

logger = logging.getLogger(__name__)

_original_index = admin.site.index
_PATCHED = False


def _custom_admin_index(request, extra_context=None):
    extra_context = extra_context or {}

    try:
        from accounts.models import CustomerProfile
        from billing.models import Invoice
        from core.models import Project, ProjectEnquiry
        from hosting.models import DomainOrder, HostingAccount

        now = timezone.now()
        six_months_ago = (now - timedelta(days=180)).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # KPI aggregations
        total_revenue = (
            Invoice.objects.filter(status="paid").aggregate(s=Sum("amount_mwk"))["s"] or 0
        )
        unpaid_qs = Invoice.objects.filter(status__in=("unpaid", "overdue"))
        unpaid_amount = unpaid_qs.aggregate(s=Sum("amount_mwk"))["s"] or 0

        extra_context["ik_stats"] = {
            "total_revenue": total_revenue,
            "paid_invoices_count": Invoice.objects.filter(status="paid").count(),
            "unpaid_amount": unpaid_amount,
            "unpaid_invoices_count": unpaid_qs.count(),
            "active_hosting": HostingAccount.objects.filter(status="active").count(),
            "pending_hosting": HostingAccount.objects.filter(status="pending_activation").count(),
            "active_domains": DomainOrder.objects.filter(status="active").count(),
            "total_domains": DomainOrder.objects.count(),
            "new_enquiries": ProjectEnquiry.objects.filter(status="new").count(),
            "total_enquiries": ProjectEnquiry.objects.count(),
            "total_customers": CustomerProfile.objects.count(),
            "total_projects": Project.objects.count(),
            "recent_invoices": Invoice.objects.select_related("customer").order_by("-created_at")[:5],
            "recent_enquiries": ProjectEnquiry.objects.order_by("-created_at")[:5],
        }

        # Chart 1: Monthly Revenue (last 6 months)
        monthly = (
            Invoice.objects.filter(status="paid", created_at__gte=six_months_ago)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(total=Sum("amount_mwk"))
            .order_by("month")
        )
        rev_labels = [
            m["month"].strftime("%b %Y") for m in monthly if m["month"] is not None
        ]
        rev_values = [
            float(m["total"] or 0) for m in monthly if m["month"] is not None
        ]

        # Chart 2: Invoice Statuses
        inv_map = {
            row["status"]: row["c"]
            for row in Invoice.objects.values("status").annotate(c=Count("id"))
        }

        # Chart 3: Hosting Account Statuses
        host_map = {
            row["status"]: row["c"]
            for row in HostingAccount.objects.values("status").annotate(c=Count("id"))
        }

        # Chart 4: Enquiries Pipeline
        enq_map = {
            row["status"]: row["c"]
            for row in ProjectEnquiry.objects.values("status").annotate(c=Count("id"))
        }

        extra_context["ik_charts"] = {
            "revenue": {
                "labels": rev_labels or ["No paid data"],
                "values": rev_values or [0],
            },
            "invoices": {
                "labels": ["Paid", "Unpaid", "Overdue", "Failed"],
                "values": [
                    inv_map.get("paid", 0),
                    inv_map.get("unpaid", 0),
                    inv_map.get("overdue", 0),
                    inv_map.get("failed", 0),
                ],
            },
            "hosting": {
                "labels": ["Active", "Pending", "Suspended", "Expired", "Cancelled"],
                "values": [
                    host_map.get("active", 0),
                    host_map.get("pending_activation", 0),
                    host_map.get("suspended", 0),
                    host_map.get("expired", 0),
                    host_map.get("cancelled", 0),
                ],
            },
            "enquiries": {
                "labels": ["New", "Reviewing", "Contacted", "Proposal Sent", "Closed"],
                "values": [
                    enq_map.get("new", 0),
                    enq_map.get("reviewing", 0),
                    enq_map.get("contacted", 0),
                    enq_map.get("proposal_sent", 0),
                    enq_map.get("closed", 0),
                ],
            },
        }
    except Exception:
        logger.exception("Failed to load IKPixels admin dashboard stats")

    return _original_index(request, extra_context=extra_context)


def patch_admin_dashboard():
    global _PATCHED
    if _PATCHED:
        return
    _PATCHED = True
    admin.site.index = _custom_admin_index
    admin.site.site_header = "IKPixels Investment Admin"
    admin.site.site_title = "IKPixels Admin"
    admin.site.index_title = "Dashboard & Analytics"