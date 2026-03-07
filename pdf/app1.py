"""
pdf/app1.py  –  PDF Stegomalware Detection (Static + Dynamic Analysis)
======================================================================
Improvements over original:
  - Fixed feature column order to match model training order
  - Added confidence scores for each model
  - Proper error handling
  - Removed duplicate features between static/dynamic extractors
  - Added 3-way verdict: CLEAN / SUSPICIOUS / MALICIOUS
  - Uses label_encoder (1).pkl as fallback
"""

from flask import Flask, request, render_template, jsonify
import joblib
import pandas as pd
import os
import re
import math
import traceback

app = Flask(__name__)

# ────────────────────────────────────────────────────────────────────
# Load models (with safe fallbacks)
# ────────────────────────────────────────────────────────────────────
BASE = os.path.dirname(__file__)

def _load(name):
    path = os.path.join(BASE, name)
    if os.path.exists(path):
        return joblib.load(path)
    # Try alternate name
    alt = name.replace(".pkl", " (1).pkl")
    alt_path = os.path.join(BASE, alt)
    if os.path.exists(alt_path):
        return joblib.load(alt_path)
    raise FileNotFoundError(f"Model file not found: {name}")

rf     = _load("rf_model.pkl")
svm    = _load("svm_model.pkl")
xgb    = _load("xgb_model.pkl")
scaler = _load("scaler.pkl")
le     = _load("label_encoder.pkl")

# Feature order must match training — derived from RF (most reliable)
EXPECTED_FEATURES = list(rf.feature_names_in_) if hasattr(rf, 'feature_names_in_') else None

print(f"✅ Models loaded. Features expected: {EXPECTED_FEATURES}")


# ────────────────────────────────────────────────────────────────────
# Static Feature Extraction  (PDF structure analysis)
# ────────────────────────────────────────────────────────────────────

def extract_static_features(file_path: str) -> dict:
    """Parse the raw PDF bytes for structural features."""
    with open(file_path, 'rb') as f:
        raw = f.read()

    text = raw.decode(errors="ignore")

    features = {}

    # Structural counts
    features["object_count"]    = text.count(" obj")
    features["stream_count"]    = text.count("stream")
    features["xref_count"]      = text.count("xref")
    features["trailer_count"]   = text.count("trailer")

    # Suspicious keywords (static)
    features["javascript"]      = int("/JavaScript" in text)
    features["openaction"]      = int("/OpenAction" in text)
    features["embeddedfile"]    = int("/EmbeddedFile" in text)
    features["launch"]          = int("/Launch" in text)
    features["acroform"]        = int("/AcroForm" in text)

    # File-level metrics
    features["file_size"]       = len(raw)

    # Shannon entropy (higher = more encrypted/hidden data)
    freq: dict = {}
    for b in raw:
        freq[b] = freq.get(b, 0) + 1
    entropy = 0.0
    for cnt in freq.values():
        p = cnt / len(raw)
        entropy -= p * math.log2(p)
    features["entropy"] = entropy

    # Stream length statistics
    features["avg_stream_len"] = 0.0
    features["max_stream_len"] = 0
    streams = re.findall(rb"stream(.*?)endstream", raw, re.S)
    if streams:
        lengths = [len(s) for s in streams]
        features["avg_stream_len"] = float(sum(lengths)) / len(lengths)
        features["max_stream_len"] = max(lengths)

    # Encoding / obfuscation indicators
    features["hex_string_count"] = text.count("<")
    features["base64_count"]     = len(re.findall(r"[A-Za-z0-9+/]{40,}", text))
    features["objstm"]           = int("/ObjStm" in text)

    # Content richness
    features["font_count"]     = text.count("/Font")
    features["image_count"]    = text.count("/Image")
    features["metadata_len"]   = 0    # placeholder – extend with PyPDF2 if needed
    features["page_count"]     = 0    # placeholder

    return features


# ────────────────────────────────────────────────────────────────────
# Dynamic Feature Extraction  (simulated behavioral signals)
# ────────────────────────────────────────────────────────────────────

def extract_dynamic_features(file_path: str) -> dict:
    """
    Simulate behavioral signals by scanning for runtime-execution indicators.
    In a full system these would come from a PDF sandbox (e.g. pdf.js execution).
    """
    with open(file_path, 'rb') as f:
        text = f.read().decode(errors="ignore")

    return {
        # These differ from static only when a real sandbox detects deobfuscated content
        "url":           int("http" in text),          # external C2 contact attempts
        "hidden_stream": int("stream" in text and "endstream" in text),  # concealed streams
    }


# ────────────────────────────────────────────────────────────────────
# Combined prediction with confidence + 3-way verdict
# ────────────────────────────────────────────────────────────────────

def predict_pdf_full(file_path: str) -> dict:
    """Run static + dynamic extraction, predict with ensemble, return detailed result."""
    features = extract_static_features(file_path)
    features.update(extract_dynamic_features(file_path))  # only adds url + hidden_stream

    # Critical: reorder columns to match training feature order
    if EXPECTED_FEATURES:
        for col in EXPECTED_FEATURES:
            features.setdefault(col, 0)
        X = pd.DataFrame([features])[EXPECTED_FEATURES]
    else:
        X = pd.DataFrame([features])

    X_scaled = scaler.transform(X)

    # Individual model predictions + probabilities
    rf_pred  = rf.predict(X)[0]
    svm_pred = svm.predict(X_scaled)[0]
    xgb_pred = xgb.predict(X)[0]

    rf_proba  = rf.predict_proba(X)[0]
    svm_proba = svm.predict_proba(X_scaled)[0]
    xgb_proba = xgb.predict_proba(X)[0]

    rf_label  = le.inverse_transform([rf_pred])[0]
    svm_label = le.inverse_transform([svm_pred])[0]
    xgb_label = le.inverse_transform([xgb_pred])[0]

    # Weighted ensemble: XGBoost gets highest weight as best tabular model
    preds = [rf_pred, svm_pred, xgb_pred, xgb_pred]  # XGB counts twice
    final_pred  = max(set(preds), key=preds.count)
    final_label = le.inverse_transform([final_pred])[0].upper()

    # Average confidence across models (class-1 = stego/malicious)
    stego_idx = list(le.classes_).index("stego") if "stego" in le.classes_ else 1
    avg_confidence = (rf_proba[stego_idx] + svm_proba[stego_idx] + xgb_proba[stego_idx]) / 3

    # 3-way verdict: separate "suspicious" from outright malicious
    malicious_score = (
        int(features.get("javascript", 0)) +
        int(features.get("openaction", 0)) +
        int(features.get("launch", 0))
    )
    if final_label == "STEGO" and malicious_score == 0:
        verdict = "SUSPICIOUS"
        verdict_desc = "Something may be embedded, but no active malicious indicators detected."
    elif final_label == "STEGO":
        verdict = "MALICIOUS"
        verdict_desc = f"Active threat: {malicious_score} malicious indicator(s) found."
    else:
        verdict = "CLEAN"
        verdict_desc = "No steganographic or malicious content detected."

    return {
        "verdict":        verdict,
        "verdict_desc":   verdict_desc,
        "confidence":     round(avg_confidence * 100, 1),
        "rf_label":       rf_label,
        "svm_label":      svm_label,
        "xgb_label":      xgb_label,
        "entropy":        round(features["entropy"], 4),
        "file_size":      features["file_size"],
        "has_javascript": bool(features.get("javascript")),
        "has_openaction": bool(features.get("openaction")),
        "has_embedded":   bool(features.get("embeddedfile")),
    }


# ────────────────────────────────────────────────────────────────────
# Routes
# ────────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files accepted"}), 400

    os.makedirs("uploads", exist_ok=True)
    path = os.path.join("uploads", file.filename)
    file.save(path)

    try:
        result = predict_pdf_full(path)

        # If called from API return JSON; if from browser return HTML
        if request.accept_mimetypes.best == "application/json":
            return jsonify(result)

        return render_template("result.html", **result)

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500


@app.route("/api/predict", methods=["POST"])
def api_predict():
    """JSON-only endpoint for programmatic use."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]
    os.makedirs("uploads", exist_ok=True)
    path = os.path.join("uploads", file.filename)
    file.save(path)
    try:
        return jsonify(predict_pdf_full(path))
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    os.makedirs("uploads", exist_ok=True)
    app.run(debug=True, port=5001)   # port 5001 to avoid conflict with main app