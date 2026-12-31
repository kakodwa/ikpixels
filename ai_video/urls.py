from django.urls import path
from . import api_views

app_name = "ai_video"

urlpatterns = [
    path("auth/login/", api_views.api_login, name="api_login"),
    path("auth/logout/", api_views.api_logout, name="api_logout"),
    path("wallet/", api_views.api_wallet, name="api_wallet"),
    path("models/", api_views.api_models, name="api_models"),
    path("videos/", api_views.api_video_list, name="api_video_list"),
    path("videos/generate/", api_views.api_generate_video, name="api_generate_video"),
    path("videos/<uuid:request_id>/", api_views.api_video_detail, name="api_video_detail"),
]