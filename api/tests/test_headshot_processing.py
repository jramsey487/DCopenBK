"""Tests for local headshot crop processing."""
import io

from django.test import SimpleTestCase
from PIL import Image

from api.utils.headshot_processing import render_headshot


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
