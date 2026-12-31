from datetime import timedelta
import os
import replicate
from django.conf import settings
from django.utils import timezone

from wallet.services import add_credits, deduct_credits
from .cloudinary_service import (
    delete_cloudinary_asset,
    upload_input_image,
    upload_output_video_from_url,
)
from .models import VideoGenerationRequest


def _get_client():
    token = settings.REPLICATE_API_TOKEN or os.environ.get("REPLICATE_API_TOKEN", "")
    return replicate.Client(api_token=token)


def start_video_generation(user, model_config, image_file, prompt, duration_seconds=None):
    """
    1. Deducts credits atomically (raises InsufficientCreditsError if low).
    2. Uploads input image to Cloudinary.
    3. Creates a VideoGenerationRequest and submits prediction to Replicate.
    4. Refunds automatically if upload or submission fails.
    """
    duration = duration_seconds or model_config.default_duration_seconds
    credit_cost = model_config.credit_cost

    # Create the DB record first so we have a unique request_id for idempotency
    gen = VideoGenerationRequest.objects.create(
        user=user,
        model_config=model_config,
        prompt=prompt.strip(),
        duration_seconds=duration,
        credits_charged=credit_cost,
        cost_usd=model_config.estimated_cost_usd,
        status="queued",
    )

    ref = f"AI-DEBIT-{gen.request_id}"

    # Step 1: Atomic credit deduction
    try:
        deduct_credits(
            user=user,
            amount=credit_cost,
            reference=ref,
            description=f"AI Video ({model_config.name})",
        )
    except Exception:
        gen.delete()
        raise

    # Step 2: Upload input image to Cloudinary
    try:
        input_url, input_public_id = upload_input_image(image_file, user.id, gen.request_id)
        gen.input_image_url = input_url
        gen.input_cloudinary_id = input_public_id
        gen.save(update_fields=["input_image_url", "input_cloudinary_id"])
    except Exception as exc:
        _refund_and_fail(gen, f"Image upload failed: {exc}")
        raise

    # Step 3: Submit prediction to Replicate
    try:
        client = _get_client()
        prediction = client.predictions.create(
            model=model_config.replicate_model_id,
            input={
                "image": input_url,
                "prompt": gen.prompt,
            },
        )
        gen.replicate_prediction_id = prediction.id
        gen.status = "processing"
        gen.save(update_fields=["replicate_prediction_id", "status"])
    except Exception as exc:
        _refund_and_fail(gen, f"Replicate submission failed: {exc}")
        raise

    return gen


def sync_generation_status(gen):
    """
    Checks Replicate for the latest status of a processing prediction.
    - On success: saves video to Cloudinary, deletes temporary input image, sets 7-day expiry.
    - On failure/cancel: refunds credits automatically.
    """
    if gen.status in ("succeeded", "failed") or not gen.replicate_prediction_id:
        return gen

    client = _get_client()
    prediction = client.predictions.get(gen.replicate_prediction_id)

    if prediction.status == "succeeded":
        output = prediction.output
        video_url = output[0] if isinstance(output, list) else str(output)

        try:
            cloud_url, cloud_public_id = upload_output_video_from_url(
                video_url, gen.user_id, gen.request_id
            )
            gen.output_video_url = cloud_url
            gen.output_cloudinary_id = cloud_public_id
        except Exception:
            # Fall back to Replicate's URL temporarily if Cloudinary upload fails
            gen.output_video_url = video_url

        # Clean up temporary input image right away to save Cloudinary space
        if gen.input_cloudinary_id:
            delete_cloudinary_asset(gen.input_cloudinary_id, resource_type="image")
            gen.input_cloudinary_id = ""

        retention_days = getattr(settings, "AI_OUTPUT_VIDEO_RETENTION_DAYS", 7)
        now = timezone.now()
        gen.status = "succeeded"
        gen.completed_at = now
        gen.expires_at = now + timedelta(days=retention_days)
        gen.save()

    elif prediction.status in ("failed", "canceled"):
        error_msg = str(prediction.error or f"Prediction {prediction.status}.")
        _refund_and_fail(gen, error_msg)

    return gen


def _refund_and_fail(gen, error_message):
    """Marks a generation failed, cleans up any temp input image, and refunds credits once."""
    if gen.input_cloudinary_id:
        delete_cloudinary_asset(gen.input_cloudinary_id, resource_type="image")
        gen.input_cloudinary_id = ""

    if not gen.credits_refunded and gen.credits_charged > 0:
        add_credits(
            user=gen.user,
            amount=gen.credits_charged,
            reference=f"AI-REFUND-{gen.request_id}",
            description=f"Refund for failed AI video ({gen.model_config.name})",
            tx_type="refund",
        )
        gen.credits_refunded = True

    gen.status = "failed"
    gen.error_message = error_message[:1000]
    gen.completed_at = timezone.now()
    gen.save()