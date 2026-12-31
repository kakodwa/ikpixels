from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from ai_video.cloudinary_service import delete_cloudinary_asset
from ai_video.models import VideoGenerationRequest


class Command(BaseCommand):
    help = "Deletes expired AI output videos and leftover input images from Cloudinary."

    def handle(self, *args, **options):
        now = timezone.now()
        input_cutoff = now - timedelta(
            hours=getattr(settings, "AI_INPUT_IMAGE_RETENTION_HOURS", 24)
        )

        deleted_images = 0
        for gen in VideoGenerationRequest.objects.filter(
            created_at__lt=input_cutoff
        ).exclude(input_cloudinary_id=""):
            if delete_cloudinary_asset(gen.input_cloudinary_id, resource_type="image"):
                gen.input_cloudinary_id = ""
                gen.save(update_fields=["input_cloudinary_id"])
                deleted_images += 1

        deleted_videos = 0
        for gen in VideoGenerationRequest.objects.filter(
            expires_at__lt=now
        ).exclude(output_cloudinary_id=""):
            if delete_cloudinary_asset(gen.output_cloudinary_id, resource_type="video"):
                gen.output_cloudinary_id = ""
                gen.output_video_url = ""
                gen.save(update_fields=["output_cloudinary_id", "output_video_url"])
                deleted_videos += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Cleanup complete: {deleted_images} input images and {deleted_videos} expired videos removed."
            )
        )