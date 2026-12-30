from django.urls import path
from . import views

app_name = "hosting"

urlpatterns = [
    path("", views.package_list, name="packages"),
    path("order/<slug:slug>/", views.order_package, name="order"),
    path("dashboard/", views.customer_dashboard, name="dashboard"),
    path("domains/", views.domain_search, name="domain_search"),
    path("domains/order/", views.domain_order, name="domain_order"),
    path("domains/<int:domain_id>/dns/", views.manage_dns, name="manage_dns"),
    path("domains/transfer/", views.transfer_domain, name="transfer_domain"),
    path("ssl/order/", views.order_ssl, name="order_ssl"),
    path("domains/<int:domain_id>/renew/", views.renew_domain_view, name="renew_domain"),
    path("accounts/<int:account_id>/renew/", views.renew_hosting_view, name="renew_hosting"),
    path("domains/<int:domain_id>/email-forwarding/",views.manage_email_forwarding,name="manage_email_forwarding",),
]