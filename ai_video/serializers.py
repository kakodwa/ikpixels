from rest_framework import serializers
from wallet.models import CreditPackage, CreditTransaction, CreditWallet
from .models import AIModelConfig, VideoGenerationRequest


class CreditPackageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditPackage
        fields = ("id", "name", "slug", "price_mwk", "credits")


class CreditTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditTransaction
        fields = ("id", "tx_type", "amount", "balance_after", "reference", "description", "created_at")


class CreditWalletSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = CreditWallet
        fields = ("username", "email", "balance", "updated_at")


class AIModelConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModelConfig
        fields = ("id", "name", "credit_cost", "default_duration_seconds")


class VideoGenerationSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="model_config.name", read_only=True)

    class Meta:
        model = VideoGenerationRequest
        fields = (
            "request_id",
            "model_name",
            "prompt",
            "duration_seconds",
            "input_image_url",
            "output_video_url",
            "credits_charged",
            "credits_refunded",
            "status",
            "error_message",
            "expires_at",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields