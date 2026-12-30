# billing/views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from .models import Invoice


@login_required
def invoice_detail(request, invoice_number):
    invoice = get_object_or_404(
        Invoice.objects.select_related("order__package"),
        invoice_number=invoice_number,
        customer=request.user,
    )
    return render(request, "billing/invoice_detail.html", {"invoice": invoice})