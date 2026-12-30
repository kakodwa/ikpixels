from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("pay/<str:invoice_number>/", views.initiate_payment, name="initiate"),
    path("return/<str:tx_ref>/", views.payment_return, name="return"),
    path("webhook/", views.paychangu_webhook, name="webhook"),
]