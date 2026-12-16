"""Tests for local headshot crop processing and safe promotion behavior."""
import io
from unittest.mock import patch

from django.test import SimpleTestCase
from PIL import Image

from api.utils.headshot_processing import render_headshot, store_ballkid_headshot


class HeadshotProcessingTests(SimpleTestCase):
    def make_image(self, size=(800, 600), color=(40, 120, 200)):
        image = Image.new("RGB", size, color)
        stream = io.BytesIO()
        image.save(stream, format="JPEG")
        stream.seek(0)
        return stream

    def test_returns_square_jpeg(self):
        result = render_headshot(self.make_image())
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.size, (512, 512))
            self.assertEqual(image.format, "JPEG")

    def test_center_crop_fallback_handles_no_detectable_face(self):
        # A uniform image has no face features; processing must still succeed.
        result = render_headshot(self.make_image((640, 480), (90, 90, 90)))
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.size, (512, 512))

    @patch("api.utils.headshot_processing.default_storage")
    @patch("api.utils.headshot_processing.render_headshot", return_value=b"processed")
    def test_storage_failure_does_not_fall_back_to_original_upload_url(
        self, _render, storage
    ):
        storage.save.side_effect = OSError("R2 unavailable")

        class SourceField:
            @property
            def url(self):
                raise AssertionError("Original applicant URL must never be used")

        self.assertIsNone(store_ballkid_headshot(SourceField(), 123))
        storage.save.assert_called_once()

    @patch("api.utils.headshot_processing.render_headshot", side_effect=ValueError("bad image"))
    def test_processing_failure_returns_no_profile_image(self, _render):
        class SourceField:
            @property
            def url(self):
                raise AssertionError("Original applicant URL must never be used")

        self.assertIsNone(store_ballkid_headshot(SourceField(), 123))
