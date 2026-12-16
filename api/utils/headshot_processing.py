"""Free, local face-centered headshot processing.

The original applicant upload remains untouched in application storage. This
module creates a separate square JPEG for the Ballkid profile image. OpenCV's
bundled Haar cascade is used when available; if it cannot detect a face, the
crop falls back to the center of the image.
"""
import io
import logging
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

PROFILE_IMAGE_SIZE = 512
MAX_DETECTION_SIZE = 1200


def _face_crop_box(image):
    """Return a square crop around the largest detected face, or a center crop."""
    width, height = image.size
    side = min(width, height)
    fallback = ((width - side) // 2, (height - side) // 2,
                (width - side) // 2 + side, (height - side) // 2 + side)

    try:
        import cv2
        import numpy as np

        gray = ImageOps.grayscale(image)
        scale = min(1.0, MAX_DETECTION_SIZE / max(width, height))
        if scale < 1.0:
            gray = gray.resize(
                (max(1, int(width * scale)), max(1, int(height * scale))),
                Image.Resampling.LANCZOS,
            )
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        if cascade.empty():
            return fallback
        faces = cascade.detectMultiScale(
            np.asarray(gray),
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(24, 24),
        )
        if len(faces) == 0:
            return fallback

        # Prefer the largest face if a photo contains more than one person.
        fx, fy, fw, fh = max(faces, key=lambda face: int(face[2]) * int(face[3]))
        fx, fy, fw, fh = [int(round(value / scale)) for value in (fx, fy, fw, fh)]

        crop_side = min(side, max(fw, fh) * 2.6)
        crop_side = max(1, int(round(crop_side)))
        center_x = fx + fw / 2
        # Keep the face slightly above the vertical center for a natural headshot.
        center_y = fy + fh * 0.58
        left = int(round(center_x - crop_side / 2))
        top = int(round(center_y - crop_side / 2))
        left = max(0, min(left, width - crop_side))
        top = max(0, min(top, height - crop_side))
        return (left, top, left + crop_side, top + crop_side)
    except Exception:
        # Detection is an enhancement, not a reason to reject an application.
        logger.debug("Face detection unavailable; using center crop.", exc_info=True)
        return fallback


def render_headshot(source_file, size=PROFILE_IMAGE_SIZE):
    """Read an uploaded image and return a centered square JPEG byte string."""
    is_storage_file = hasattr(source_file, "storage") and hasattr(source_file, "name")
    if is_storage_file:
        source_file.open("rb")
    try:
        if hasattr(source_file, "seek"):
            source_file.seek(0)
        raw = source_file.read()
    finally:
        if is_storage_file:
            source_file.close()

    with Image.open(io.BytesIO(raw)) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        # Avoid spending CPU on huge uploads while preserving enough detail
        # for a 512px profile photo.
        image.thumbnail((4096, 4096), Image.Resampling.LANCZOS)
        crop = image.crop(_face_crop_box(image))
        crop = ImageOps.fit(
            crop,
            (size, size),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        output = io.BytesIO()
        crop.save(output, format="JPEG", quality=88, optimize=True)
        return output.getvalue()


def store_ballkid_headshot(source_field, application_id):
    """Save a distinct processed profile image and return its public URL.

    Fail closed if processing or storage fails. Returning the original
    applicant-upload URL here could expose an unprocessed original photo
    through the public Ballkid profile-image field.
    """
    if not source_field:
        return None
    try:
        content = render_headshot(source_field)
        name = f"headshots/{application_id}/{uuid.uuid4().hex}.jpg"
        saved_name = default_storage.save(name, ContentFile(content))
        return default_storage.url(saved_name)
    except Exception:
        logger.exception(
            "Could not create processed headshot for application %s; "
            "leaving the Ballkid profile image unchanged.",
            application_id,
        )
        return None
