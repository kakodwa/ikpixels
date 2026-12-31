import uuid
from django.conf import settings
from django.db import models


class AIModelConfig(models.Model):
    name = models.CharField(max_length=100)
    replicate_model_id = models.CharField(max_length=200, help_text="e.g. owner/model-name")
    credit_cost = models.PositiveIntegerField(default=5)
    estimated_cost_usd = models.DecimalField(max_digits=8, decimal_places=4, default=0.05)
    default_duration_seconds = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.credit_cost} credits)"


class VideoGenerationRequest(models.Model):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("processing", "Processing"),
        ("succeeded", "Succeeded"),
        ("failed", "Failed"),
    ]

    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_videos")
    model_config = models.ForeignKey(AIModelConfig, on_delete=models.PROTECT)
    prompt = models.TextField()
    duration_seconds = models.PositiveSmallIntegerField(default=5)

    # Media URLs & Cloudinary public IDs for automated cleanup
    input_image_url = models.URLField(max_length=500, blank=True)
    input_cloudinary_id = models.CharField(max_length=255, blank=True)
    output_video_url = models.URLField(max_length=500, blank=True)
    output_cloudinary_id = models.CharField(max_length=255, blank=True)

    # Tracking & Financials
    replicate_prediction_id = models.CharField(max_length=120, blank=True)
    credits_charged = models.PositiveIntegerField()
    credits_refunded = models.BooleanField(default=False)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    error_message = models.TextField(blank=True)

    # Retention policy
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.request_id} — {self.user.username} ({self.status})"