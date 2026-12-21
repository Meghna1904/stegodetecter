"""Protected static image analysis preview for the original StegoGuard checkpoint."""
import hmac
import os
from pathlib import Path

import torch
from flask import Flask, jsonify, request
from PIL import Image, UnidentifiedImageError
from torchvision import transforms
from werkzeug.exceptions import RequestEntityTooLarge

from image_model import StegoHighClassNet


def create_app(preview_key=None, weights_path=None):
    key = preview_key or os.environ.get("PREVIEW_ACCESS_KEY", "")
    if len(key) < 32:
        raise ValueError("Configure PREVIEW_ACCESS_KEY with at least 32 characters.")
    weights = Path(weights_path or os.environ.get("STEGO_MODEL_PATH", "image/best_model.pth"))
    torch.set_num_threads(1)
    model = StegoHighClassNet()
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    model.eval()
    prepare = transforms.Compose([transforms.Resize((256, 256)), transforms.ToTensor()])

    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=5 * 1024 * 1024, MAX_FORM_MEMORY_SIZE=128 * 1024, MAX_FORM_PARTS=3)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return jsonify(error="Upload exceeds the preview limits."), 413

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", analysis="static_image_only")

    @app.post("/api/predict/image")
    def predict_image():
        candidate = request.headers.get("X-Preview-Key", "")
        if not hmac.compare_digest(key.encode(), candidate.encode()):
            return jsonify(error="Preview access required."), 403
        file = request.files.get("file")
        if not file:
            return jsonify(error="Choose one PNG or JPEG image."), 400
        try:
            with Image.open(file.stream, formats=("PNG", "JPEG")) as image:
                if image.width * image.height > 4_000_000 or getattr(image, "n_frames", 1) != 1:
                    return jsonify(error="Image exceeds the size or frame limit."), 413
                batch = prepare(image.convert("RGB")).unsqueeze(0)
        except Image.DecompressionBombError:
            return jsonify(error="Image exceeds the size limit."), 413
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            return jsonify(error="Could not read a supported image."), 415
        with torch.inference_mode():
            score = float(torch.sigmoid(model(batch)).item())
        return jsonify(
            analysis="static_image_only",
            static_score=score,
            details=["Static model score. This preview does not provide a safety verdict."],
        )

    return app
