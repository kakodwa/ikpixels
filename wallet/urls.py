from django.urls import path
from . import views

app_name = "wallet"

urlpatterns = [
    path("credits/", views.credits_portal, name="credits"),
    path("credits/buy/<slug:slug>/", views.buy_credits, name="buy_credits"),
]