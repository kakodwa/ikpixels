import cloudinary
import cloudinary.uploader
from django.conf import settings


def _configure():
    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True,
    )


def upload_input_image(file_obj, user_id, request_id):
    """Uploads temporary input image to Cloudinary under ikpixels/ai_inputs/{user_id}/."""
    _configure()
    result = cloudinary.uploader.upload(
        file_obj,
        folder=f"ikpixels/ai_inputs/{user_id}",
        public_id=str(request_id),
        resource_type="image",
        overwrite=True,
    )
    return result["secure_url"], result["public_id"]


def upload_output_video_from_url(video_url, user_id, request_id):
    """Copies the generated video from Replicate's temporary URL into Cloudinary."""
    _configure()
    result = cloudinary.uploader.upload(
        video_url,
        folder=f"ikpixels/ai_videos/{user_id}",
        public_id=str(request_id),
        resource_type="video",
        overwrite=True,
    )
    return result["secure_url"], result["public_id"]


def delete_cloudinary_asset(public_id, resource_type="image"):
    """Deletes an image or video from Cloudinary; ignores missing assets."""
    if not public_id:
        return False
    _configure()
    try:
        cloudinary.uploader.destroy(public_id, resource_type=resource_type)
        return True
    except Exception:
        return False