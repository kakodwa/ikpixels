from django.contrib import admin
from .models import AIModelConfig, VideoGenerationRequest


@admin.register(AIModelConfig)
class AIModelConfigAdmin(admin.ModelAdmin):
    list_display = ("name", "replicate_model_id", "credit_cost", "estimated_cost_usd", "default_duration_seconds", "is_active")
    list_editable = ("credit_cost", "estimated_cost_usd", "is_active")


@admin.register(VideoGenerationRequest)
class VideoGenerationRequestAdmin(admin.ModelAdmin):
    list_display = ("request_id", "user", "model_config", "status", "credits_charged", "credits_refunded", "cost_usd", "created_at")
    list_filter = ("status", "credits_refunded", "model_config", "created_at")
    search_fields = ("request_id", "user__username", "prompt", "replicate_prediction_id")
    readonly_fields = ("request_id", "created_at", "completed_at")