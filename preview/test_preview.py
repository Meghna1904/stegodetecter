from io import BytesIO
from pathlib import Path
import unittest

from PIL import Image
from app import create_app


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = "synthetic-test-preview-key-for-unit-tests"
        weights = Path(__file__).resolve().parent.parent / "image" / "best_model.pth"
        cls.client = create_app(cls.key, weights).test_client()

    def test_health_and_access(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.post("/api/predict/image").status_code, 403)

    def test_benign_rgb_image(self):
        image = BytesIO()
        Image.new("RGB", (32, 32), "#447799").save(image, format="PNG")
        image.seek(0)
        result = self.client.post("/api/predict/image", data={"file": (image, "fixture.png")},
                                  headers={"X-Preview-Key": self.key})
        self.assertEqual(result.status_code, 200)
        self.assertTrue(0 <= result.json["static_score"] <= 1)
        self.assertEqual(result.json["analysis"], "static_image_only")

    def test_invalid_input_and_route_boundary(self):
        result = self.client.post("/api/predict/image", data={"file": (BytesIO(b"demo text"), "fixture.png")},
                                  headers={"X-Preview-Key": self.key})
        self.assertEqual(result.status_code, 415)
        for route in ["/api/scan_local", "/api/delete_file", "/api/embed/image", "/api/extract/image"]:
            self.assertEqual(self.client.post(route).status_code, 404)
