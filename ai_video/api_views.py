from django.contrib.auth import authenticate
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from wallet.models import CreditPackage, CreditWallet
from wallet.services import InsufficientCreditsError
from .models import AIModelConfig, VideoGenerationRequest
from .replicate_service import start_video_generation, sync_generation_status
from .serializers import (
    AIModelConfigSerializer,
    CreditPackageSerializer,
    CreditTransactionSerializer,
    CreditWalletSerializer,
    VideoGenerationSerializer,
)


import logging
logger = logging.getLogger(__name__)


@api_view(["POST"])
@permission_classes([AllowAny])
def api_login(request):
    """Returns a DRF auth token + user wallet balance for Flutter."""
    username = request.data.get("username", "").strip()
    password = request.data.get("password", "")

    user = authenticate(username=username, password=password)
    if not user:
        return Response(
            {"error": "Invalid username or password."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    wallet, _ = CreditWallet.objects.get_or_create(user=user)
    return Response(
        {
            "token": token.key,
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
            },
            "credit_balance": wallet.balance,
        }
    )


@api_view(["POST"])
def api_logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"status": "logged_out"})


@api_view(["GET"])
def api_wallet(request):
    wallet, _ = CreditWallet.objects.get_or_create(user=request.user)
    txs = wallet.transactions.all()[:30]
    packages = CreditPackage.objects.filter(is_active=True)
    return Response(
        {
            "wallet": CreditWalletSerializer(wallet).data,
            "transactions": CreditTransactionSerializer(txs, many=True).data,
            "packages": CreditPackageSerializer(packages, many=True).data,
        }
    )


@api_view(["GET"])
def api_models(request):
    models_qs = AIModelConfig.objects.filter(is_active=True)
    return Response(AIModelConfigSerializer(models_qs, many=True).data)


@api_view(["GET"])
def api_video_list(request):
    videos = VideoGenerationRequest.objects.filter(user=request.user).select_related("model_config")[:50]
    return Response(VideoGenerationSerializer(videos, many=True).data)


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def api_generate_video(request):
    """Accepts multipart image + prompt + model_id from Flutter."""
    image_file = request.FILES.get("image")
    prompt = request.data.get("prompt", "").strip()
    model_id = request.data.get("model_id")

    if not image_file:
        return Response({"error": "An image file is required."}, status=status.HTTP_400_BAD_REQUEST)
    if not prompt:
        return Response({"error": "A prompt describing the video is required."}, status=status.HTTP_400_BAD_REQUEST)

    model_config = get_object_or_404(AIModelConfig, id=model_id, is_active=True)

    try:
        gen = start_video_generation(
            user=request.user,
            model_config=model_config,
            image_file=image_file,
            prompt=prompt,
        )
    except InsufficientCreditsError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)
    except Exception as exc:
        logger.exception("Video generation failed to start")
        return Response({"error": f"Generation failed to start: {exc}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response(VideoGenerationSerializer(gen).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "DELETE"])
def api_video_detail(request, request_id):
    """GET polls Replicate status; DELETE removes a video record."""
    gen = get_object_or_404(
        VideoGenerationRequest.objects.select_related("model_config"),
        request_id=request_id,
        user=request.user,
    )

    if request.method == "DELETE":
        if gen.output_cloudinary_id:
            from .cloudinary_service import delete_cloudinary_asset
            delete_cloudinary_asset(gen.output_cloudinary_id, resource_type="video")
        gen.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    if gen.status in ("queued", "processing"):
        try:
            gen = sync_generation_status(gen)
        except Exception:
            pass

    return Response(VideoGenerationSerializer(gen).data)