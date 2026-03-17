import os
import sys
import torch
import torch.nn as nn
import torch.nn.functional as F
import pandas as pd
import joblib
import subprocess
import re
import numpy as np
from PIL import Image
from torchvision import transforms
from flask import Flask, request, jsonify
from flask_cors import CORS

# Add local modules
sys.path.append(os.path.join(os.path.dirname(__file__), "image"))
from image.stego_system import StegoSystem
from audio_stego import predict_audio, embed_audio, extract_audio
from pdf_stego import predict_pdf, embed_pdf, extract_pdf
from explain_xai import compute_gradcam, compute_shap_pdf, compute_lime_audio
from audio_stego import extract_features as extract_audio_features
from pdf_stego import extract_pdf_features, extract_dynamic_features
from sandbox_sim import dynamic_analyze_pdf, dynamic_analyze_audio, dynamic_analyze_docx
from docx_stego import predict_docx, embed_docx, extract_docx, extract_docx_features

app = Flask(__name__)
CORS(app) # Allow frontend to communicate

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ------------------------
# 1. IMAGE CONFIG & MODELS
# ------------------------
HIGH_CONF = 0.80
LOW_CONF = 0.20
DELIMITER = "<<END>>"
device = torch.device("cpu")

class HighPassLayer(nn.Module):
    def __init__(self):
        super().__init__()
        kernel1 = torch.tensor([[0,0,0],[0,1,-1],[0,0,0]], dtype=torch.float32)
        kernel2 = torch.tensor([[0,0,0],[0,1,0],[0,-1,0]], dtype=torch.float32)
        kernel3 = torch.tensor([[0,-1,0],[-1,4,-1],[0,-1,0]], dtype=torch.float32)
        base_kernels = torch.stack([kernel1, kernel2, kernel3])
        base_kernels = base_kernels.unsqueeze(1)
        weight = base_kernels.repeat(3,1,1,1)
        self.weight = nn.Parameter(weight, requires_grad=False)
    def forward(self, x):
        return F.conv2d(x, self.weight, padding=1, groups=3)

class ResidualBlock(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(channels)
    def forward(self, x):
        identity = x
        out = F.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += identity
        return F.relu(out)

class StegoHighClassNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.hpf = HighPassLayer()
        self.conv1 = nn.Conv2d(9, 64, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(64)
        self.res1 = ResidualBlock(64)
        self.res2 = ResidualBlock(64)
        self.res3 = ResidualBlock(64)
        self.conv2 = nn.Conv2d(64, 128, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(128)
        self.pool = nn.AdaptiveAvgPool2d((1,1))
        self.fc = nn.Linear(128, 1)
    def forward(self, x):
        x = self.hpf(x)
        x = F.relu(self.bn1(self.conv1(x)))
        x = self.res1(x)
        x = self.res2(x)
        x = self.res3(x)
        x = F.relu(self.bn2(self.conv2(x)))
        x = self.pool(x)
        x = x.view(x.size(0), -1)
        x = self.fc(x)
        return x

static_model = StegoHighClassNet()
try:
    static_model.load_state_dict(torch.load(os.path.join("image", "best_model.pth"), map_location=device))
    static_model.eval()
    dynamic_model = joblib.load(os.path.join("image", "stego_model.pkl"))
    label_encoder = joblib.load(os.path.join("image", "label_encoder.pkl"))
    training_feature_columns = joblib.load(os.path.join("image", "feature_columns.pkl"))
except Exception as e:
    print(f"Warning: Could not load image models: {e}")

image_stego_engine = StegoSystem()

def static_predict(image_path):
    transform = transforms.Compose([
        transforms.Resize((256,256)),
        transforms.ToTensor()
    ])
    image = Image.open(image_path).convert("RGB")
    image = transform(image).unsqueeze(0)
    with torch.no_grad():
        output = static_model(image)
        prob = torch.sigmoid(output).item()
    return prob

def extract_tags_for_prediction(img_p):
    img = Image.open(img_p).convert("RGB")
    bits = ""
    for r, g, b in img.getdata():
        bits += str(r & 1) + str(g & 1) + str(b & 1)
        if len(bits) > 6000: break
    text = "".join(chr(int(bits[i:i+8], 2)) for i in range(0, len(bits), 8))
    return text.split(DELIMITER)[0] if DELIMITER in text else None

def predict_image(image_path):
    explanation = []
    static_prob = static_predict(image_path)
    explanation.append(f"Static Probability: {static_prob:.3f}")

    if static_prob >= HIGH_CONF:
        explanation.append("High confidence STEGO via static model.")
        return "STEGO", explanation

    if static_prob <= LOW_CONF:
        explanation.append("Static indicates CLEAN → Triggering dynamic analysis.")
        tags = extract_tags_for_prediction(image_path)
        cmd = ["python", os.path.join("image", "payload_sim.py")]
        if tags:
            cmd.extend(["stego", tags])
        else:
            cmd.append("clean")

        result = subprocess.run(cmd, capture_output=True, text=True)
        simulated_log = result.stdout

        keywords = [
            "Network:", "File System:", "Registry:", "Process:", "DNS Query:",
            "Sleep calls:", "System:", "Keylogger process", "temporary executable",
            "Startup Key added", "Encrypting files"
        ]
        features = {}
        for keyword in keywords:
            col = re.sub(r'[^a-zA-Z0-9_]', '_', keyword.strip()).lower()
            features[f'feature_{col}'] = len(re.findall(re.escape(keyword), simulated_log))

        df = pd.DataFrame([features])
        df = df[training_feature_columns]
        pred = dynamic_model.predict(df)[0]
        label = label_encoder.inverse_transform([pred])[0]
        explanation.append(f"Dynamic Verdict: {label.upper()}")
        return label.upper(), explanation

    explanation.append("Static uncertain → Returning STATIC result only.")
    if static_prob > 0.5:
        return "STEGO", explanation
    else:
        return "CLEAN", explanation


# ─── 2-Stage Verdict Truth Table ──────────────────────────────────────────────
#   Static  | Dynamic | Final
#   --------|---------|----------
#   STEGO   | STEGO   | STEGO  (confirmed stegomalware)
#   STEGO   | CLEAN   | SUSPICIOUS (embedded, no malicious behavior)
#   CLEAN   | STEGO   | STEGO  (dynamic evidence is decisive)
#   CLEAN   | CLEAN   | CLEAN
# ──────────────────────────────────────────────────────────────────────────────

def two_stage_verdict(static_v: str, dynamic_v: str) -> str:
    d = dynamic_v.upper() in ("STEGO", "MALICIOUS", "SUSPICIOUS")
    s = static_v.upper() in ("STEGO", "MALICIOUS", "SUSPICIOUS")
    if d:                    # dynamic flagged → always STEGO
        return "STEGO"
    elif s and not d:        # only static flagged → SUSPICIOUS
        return "SUSPICIOUS"
    else:
        return "CLEAN"


def build_details(file_type: str, static_v: str, dynamic_v: str, final_v: str,
                  static_reason: str, dynamic_reason: str) -> list:
    """Build a list of detail lines explaining the 2-stage analysis."""
    lines = []
    lines.append(f"━━━ {file_type.upper()} 2-Stage Analysis ━━━")
    lines.append("")

    # Stage 1: Static
    s_icon = "🔴" if static_v.upper() in ("STEGO", "MALICIOUS") else "🟢"
    lines.append(f"📋 Stage 1 — Static Analysis: {s_icon} {static_v.upper()}")
    lines.append(f"   {static_reason}")
    lines.append("")

    # Stage 2: Dynamic
    d_icon = "🔴" if dynamic_v.upper() in ("STEGO", "MALICIOUS") else "🟢"
    lines.append(f"🔬 Stage 2 — Dynamic Analysis: {d_icon} {dynamic_v.upper()}")
    lines.append(f"   {dynamic_reason}")
    lines.append("")

    # Final Verdict
    if final_v == "STEGO":
        s_flagged = static_v.upper() in ("STEGO", "MALICIOUS")
        d_flagged = dynamic_v.upper() in ("STEGO", "MALICIOUS")
        if s_flagged and d_flagged:
            lines.append("🚨 Final Verdict: STEGO — Both static AND dynamic analysis flagged this file.")
            lines.append("   This file contains confirmed steganographic/malicious content.")
        else:
            lines.append("🚨 Final Verdict: STEGO — Dynamic analysis detected active malicious behavior.")
            lines.append("   Runtime indicators confirm this file poses a real threat.")
    elif final_v == "SUSPICIOUS":
        lines.append("⚠️ Final Verdict: SUSPICIOUS — Static flagged, but dynamic analysis found no malicious behavior.")
        lines.append("   Something may be embedded, but no active runtime threats detected.")
    else:
        lines.append("✅ Final Verdict: CLEAN — Both static and dynamic analysis clear.")
        lines.append("   No steganographic content or malicious indicators detected.")

    return lines


# ── Per-file-type 2-stage helpers ─────────────────────────────────────────────

def _two_stage_image(filepath):
    """Image: Static = CNN prob, Dynamic = payload simulation + behavior model."""
    static_prob = static_predict(filepath)
    static_v = "STEGO" if static_prob > 0.5 else "CLEAN"
    static_reason = f"CNN confidence: {static_prob:.3f} ({'above' if static_prob > 0.5 else 'below'} 0.5 threshold)."

    # Dynamic: attempt to extract embedded tags → run payload simulator
    dynamic_v = "CLEAN"
    dynamic_reason = "No suspicious runtime behavior detected."
    try:
        tags = extract_tags_for_prediction(filepath)
        cmd = ["python", os.path.join("image", "payload_sim.py")]
        if tags:
            cmd.extend(["stego", tags])
        else:
            cmd.append("clean")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        simulated_log = result.stdout
        keywords = [
            "Network:", "File System:", "Registry:", "Process:", "DNS Query:",
            "Sleep calls:", "System:", "Keylogger process", "temporary executable",
            "Startup Key added", "Encrypting files"
        ]
        features = {}
        for keyword in keywords:
            col = re.sub(r'[^a-zA-Z0-9_]', '_', keyword.strip()).lower()
            features[f'feature_{col}'] = len(re.findall(re.escape(keyword), simulated_log))
        df = pd.DataFrame([features])
        df = df[training_feature_columns]
        pred = dynamic_model.predict(df)[0]
        label = label_encoder.inverse_transform([pred])[0].upper()
        dynamic_v = label
        if label == "STEGO":
            dynamic_reason = "Payload simulation detected suspicious runtime indicators (network activity, registry changes, etc.)."
        else:
            dynamic_reason = "Payload simulation completed — no malicious runtime behavior observed."
    except Exception as e:
        dynamic_reason = f"Dynamic analysis skipped: {str(e)}"

    final_v = two_stage_verdict(static_v, dynamic_v)
    return final_v, static_v, dynamic_v, static_reason, dynamic_reason


def _two_stage_audio(filepath):
    """Audio: Static = MFCC RF model, Dynamic = LSB pattern analysis."""
    from audio_stego import rf_model as audio_rf, extract_features as audio_feats

    # Static: RF model on MFCC features
    static_v = "CLEAN"
    static_reason = "MFCC feature analysis shows normal audio characteristics."
    if audio_rf is not None:
        feats = audio_feats(filepath)
        X = pd.DataFrame([feats])
        pred = audio_rf.predict(X)[0]
        if isinstance(pred, (int, np.integer)):
            static_v = "STEGO" if pred == 1 else "CLEAN"
        elif isinstance(pred, str):
            static_v = pred.upper()
        if static_v == "STEGO":
            static_reason = "MFCC spectral features show anomalies consistent with data embedding."
    else:
        static_reason = "Audio static model not loaded — skipped."

    # Dynamic: full sandbox behavioral analysis (payload extraction + content inspection)
    dynamic_v = "CLEAN"
    dynamic_reason = "No hidden payload or malicious indicators detected."
    try:
        dynamic_v, dynamic_reason, sandbox_result = dynamic_analyze_audio(filepath)
    except Exception as e:
        dynamic_reason = f"Sandbox analysis error: {str(e)}"

    final_v = two_stage_verdict(static_v, dynamic_v)
    return final_v, static_v, dynamic_v, static_reason, dynamic_reason


def _two_stage_pdf(filepath):
    """PDF: Static = ensemble RF/SVM/XGB on structural features, Dynamic = EOF payload + behavioral indicators."""
    from pdf_stego import rf as pdf_rf, svm as pdf_svm, xgb as pdf_xgb
    from pdf_stego import scaler as pdf_scaler, le as pdf_le
    from pdf_stego import extract_pdf_features, extract_dynamic_features

    # Static: model ensemble on structural features
    static_v = "CLEAN"
    static_reason = "PDF structural features are within normal ranges."
    try:
        features = extract_pdf_features(filepath)
        features.update(extract_dynamic_features(filepath))
        expected_order = list(pdf_rf.feature_names_in_) if hasattr(pdf_rf, 'feature_names_in_') else list(features.keys())
        for col in expected_order:
            features.setdefault(col, 0)
        X = pd.DataFrame([features])[expected_order]

        rf_pred  = pdf_rf.predict(X)[0]
        svm_pred = pdf_svm.predict(pdf_scaler.transform(X))[0]
        xgb_pred = pdf_xgb.predict(X)[0]

        preds = [rf_pred, svm_pred, xgb_pred]
        final_vote = max(set(preds), key=preds.count)
        label = pdf_le.inverse_transform([final_vote])[0].upper()
        static_v = label
        if label == "STEGO":
            static_reason = "Ensemble model (RF+SVM+XGBoost) detected anomalous structural patterns — high entropy, suspicious objects, or embedded content markers."
        else:
            static_reason = "Ensemble model (RF+SVM+XGBoost) found no structural anomalies."
    except Exception as e:
        static_reason = f"Static model error: {str(e)}"

    # Dynamic: full sandbox behavioral analysis
    dynamic_v = "CLEAN"
    dynamic_reason = "No hidden payload after %%EOF and no active malicious indicators."
    try:
        dynamic_v, dynamic_reason, sandbox_result = dynamic_analyze_pdf(filepath)
    except Exception as e:
        dynamic_reason = f"Sandbox analysis error: {str(e)}"

    final_v = two_stage_verdict(static_v, dynamic_v)
    return final_v, static_v, dynamic_v, static_reason, dynamic_reason


def _two_stage_docx(filepath):
    """DOCX: Static = RF structural features, Dynamic = payload/macro/VBA sandbox analysis."""
    # Static stage
    static_v = "CLEAN"
    static_reason = "DOCX structural features appear within normal ranges."
    try:
        verdict, details, features = predict_docx(filepath)
        static_v = verdict.upper()
        if details:
            static_reason = " | ".join(d for d in details if d.startswith(("⚠", "✅", "ℹ", "Static")))
        if not static_reason:
            static_reason = details[0] if details else "Static analysis complete."
    except Exception as e:
        static_reason = f"Static model error: {str(e)}"

    # Dynamic stage
    dynamic_v = "CLEAN"
    dynamic_reason = "No stego markers, VBA macros, or malicious XML payloads detected."
    try:
        dynamic_v, dynamic_reason, sandbox_result = dynamic_analyze_docx(filepath)
    except Exception as e:
        dynamic_reason = f"Sandbox analysis error: {str(e)}"

    final_v = two_stage_verdict(static_v, dynamic_v)
    return final_v, static_v, dynamic_v, static_reason, dynamic_reason


# ------------------------
# ROUTES
# ------------------------

@app.route("/api/predict/<file_type>", methods=["POST"])
def api_predict(file_type):
    print(f"\n[StegoGuard API] Received predict request for: {file_type}")
    print(f"Content-Type: {request.content_type}")
    
    # 1. Handle raw binary upload (from Chrome Extension MV3 workaround)
    if request.content_type and request.content_type.startswith("application/octet-stream"):
        raw_filename = request.headers.get("X-File-Name", "downloaded_file")
        import urllib.parse
        filename = urllib.parse.unquote(raw_filename)
        if not filename:
            return jsonify({"error": "Missing X-File-Name header"}), 400
            
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        with open(filepath, "wb") as f:
            f.write(request.data)
            
    # 2. Handle standard multipart/form-data upload (from Web UI)
    else:
        if "file" not in request.files:
            print("[StegoGuard API] ERROR 400: 'file' not in request.files")
            return jsonify({
                "error": "No file uploaded",
                "files_keys": list(request.files.keys()),
                "form_keys": list(request.form.keys())
            }), 400

        file = request.files["file"]
        if file.filename == "":
            print("[StegoGuard API] ERROR 400: file.filename is empty")
            return jsonify({"error": "No file selected"}), 400

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

    try:
        if file_type == "image":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_image(filepath)
        elif file_type == "audio":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_audio(filepath)
        elif file_type == "pdf":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_pdf(filepath)
        elif file_type == "docx":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_docx(filepath)
        else:
            return jsonify({"error": "Invalid file type"}), 400

        details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)

        return jsonify({
            "verdict": final_v,
            "static_verdict": static_v,
            "dynamic_verdict": dynamic_v,
            "details": details,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Internal Server Error: {str(e)}"}), 500

@app.route("/api/health", methods=["GET", "POST"])
def api_health():
    """Silent health check for the Chrome extension popup."""
    return jsonify({"status": "ok"}), 200

@app.route("/api/scan_local", methods=["POST"])
def api_scan_local():
    """Route for the Chrome extension to trigger a scan on a fully downloaded file."""
    data = request.get_json()
    if not data or "path" not in data or "type" not in data:
        return jsonify({"error": "Missing path or type in JSON payload"}), 400
        
    filepath = data["path"]
    file_type = data["type"]
    
    if not os.path.exists(filepath):
        return jsonify({"error": "File not found on disk."}), 404
        
    print(f"\n[StegoGuard Local Scan] Analyzing: {filepath}")
    try:
        if file_type == "image":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_image(filepath)
        elif file_type == "audio":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_audio(filepath)
        elif file_type == "pdf":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_pdf(filepath)
        elif file_type == "docx":
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_docx(filepath)
        else:
            return jsonify({"error": "Invalid file type"}), 400

        # If malicious, delete the requested file on the host immediately!
        deleted = False
        if final_v in ["STEGO", "MALICIOUS", "SUSPICIOUS"]:
            try:
                os.remove(filepath)
                deleted = True
                print(f"[StegoGuard Local Scan] DELETED malicious file: {filepath}")
            except Exception as e:
                print(f"[StegoGuard Local Scan] Failed to delete file: {e}")

        details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)
        return jsonify({
            "verdict": final_v,
            "static_verdict": static_v,
            "dynamic_verdict": dynamic_v,
            "details": details,
            "deleted": deleted
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Internal Server Error: {str(e)}"}), 500

@app.route("/api/embed/<file_type>", methods=["POST"])
def api_embed(file_type):
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    file = request.files["file"]
    message = request.form.get("message", "")
    password = request.form.get("password", "")
    
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
        
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
    file.save(filepath)
    output_filename = "stego_" + file.filename
    output_path = os.path.join(app.config["UPLOAD_FOLDER"], output_filename)

    try:
        if file_type == "image":
            method = request.form.get("method", "sequential")
            if method == "sequential":
                image_stego_engine.embed_sequential(filepath, output_path, message, "length", password)
            elif method == "2bit":
                image_stego_engine.embed_2bit(filepath, output_path, message, "length", password)
            elif method == "rchannel":
                image_stego_engine.embed_r_channel(filepath, output_path, message, "length", password)
            elif method == "random":
                image_stego_engine.embed_random(filepath, output_path, message, "length", password)
            else:
                image_stego_engine.embed_sequential(filepath, output_path, message, "length", password)
        elif file_type == "audio":
            embed_audio(filepath, output_path, message, password)
        elif file_type == "pdf":
            embed_pdf(filepath, output_path, message, password)
        elif file_type == "docx":
            embed_docx(filepath, output_path, message, password)
        else:
            return jsonify({"error": "Invalid file type"}), 400
            
        import mimetypes
        mime_type, _ = mimetypes.guess_type(output_path)
        from flask import send_file
        return send_file(output_path, mimetype=mime_type, as_attachment=True, download_name=output_filename)
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/extract/<file_type>", methods=["POST"])
def api_extract(file_type):
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    file = request.files["file"]
    password = request.form.get("password", "")
    
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
        
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
    file.save(filepath)

    try:
        extracted_message = ""
        if file_type == "image":
            extracted_message = image_stego_engine.auto_extract(filepath, password)
        elif file_type == "audio":
            extracted_message = extract_audio(filepath, password)
        elif file_type == "pdf":
            extracted_message = extract_pdf(filepath, password)
        elif file_type == "docx":
            extracted_message = extract_docx(filepath, password)
        else:
            return jsonify({"error": "Invalid file type"}), 400
            
        return jsonify({"message": extracted_message})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/explain/<file_type>", methods=["POST"])
def api_explain(file_type):
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
    file.save(filepath)

    try:
        if file_type == "image":
            # 2-stage verdict
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_image(filepath)
            stage_details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)

            # XAI visualization
            heatmap_b64, confidence, xai_findings = compute_gradcam(static_model, filepath)
            findings = stage_details + ["", "━━━ Grad-CAM Feature Analysis ━━━"] + xai_findings

            return jsonify({
                "verdict": final_v,
                "confidence": round(confidence * 100, 1),
                "method": "Grad-CAM",
                "heatmap": heatmap_b64,
                "findings": findings,
            })

        elif file_type == "audio":
            # 2-stage verdict
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_audio(filepath)
            stage_details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)

            # XAI visualization
            from audio_stego import rf_model as audio_rf
            if audio_rf is None:
                return jsonify({"error": "Audio model not loaded"}), 500
            features = extract_audio_features(filepath)
            proba = audio_rf.predict_proba([features])[0]
            confidence = float(np.max(proba)) * 100
            chart_b64, xai_findings = compute_lime_audio(audio_rf, features)
            findings = stage_details + ["", "━━━ LIME Feature Analysis ━━━"] + xai_findings

            return jsonify({
                "verdict": final_v,
                "confidence": round(confidence, 1),
                "method": "LIME",
                "chart": chart_b64,
                "findings": findings,
            })

        elif file_type == "pdf":
            # 2-stage verdict
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_pdf(filepath)
            stage_details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)

            # XAI visualization
            from pdf_stego import rf as pdf_rf
            if pdf_rf is None:
                return jsonify({"error": "PDF model not loaded"}), 500
            features = extract_pdf_features(filepath)
            features.update(extract_dynamic_features(filepath))
            expected_order = list(pdf_rf.feature_names_in_) if hasattr(pdf_rf, 'feature_names_in_') else list(features.keys())
            for col in expected_order:
                features.setdefault(col, 0)
            X = pd.DataFrame([features])[expected_order]
            proba = pdf_rf.predict_proba(X)[0]
            confidence = float(np.max(proba)) * 100
            chart_b64, xai_findings = compute_shap_pdf(pdf_rf, features)
            findings = stage_details + ["", "━━━ SHAP Feature Analysis ━━━"] + xai_findings

            return jsonify({
                "verdict": final_v,
                "confidence": round(confidence, 1),
                "method": "SHAP",
                "chart": chart_b64,
                "findings": findings,
            })

        elif file_type == "docx":
            from explain_xai import compute_shap_docx
            import docx_stego as _ds
            # Ensure models are loaded
            _ds._load_models()
            # 2-stage verdict
            final_v, static_v, dynamic_v, s_reason, d_reason = _two_stage_docx(filepath)
            stage_details = build_details(file_type, static_v, dynamic_v, final_v, s_reason, d_reason)

            # XAI: SHAP on the DOCX RF model (no scaler — model uses raw features)
            features = extract_docx_features(filepath)
            X = pd.DataFrame([features])[_ds.FEATURE_NAMES]
            proba = _ds.rf_model.predict_proba(X)[0]
            confidence = float(np.max(proba)) * 100
            chart_b64, xai_findings = compute_shap_docx(_ds.rf_model, features)
            findings = stage_details + ["", "━━━ SHAP Feature Analysis ━━━"] + xai_findings

            return jsonify({
                "verdict": final_v,
                "confidence": round(confidence, 1),
                "method": "SHAP",
                "chart": chart_b64,
                "findings": findings,
            })

        else:
            return jsonify({"error": "Invalid file type. Supported: image, audio, pdf, docx"}), 400

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Explanation failed: {str(e)}"}), 500


# ─── Chrome Extension: delete flagged file on user confirmation ───────────────

@app.route("/api/delete_file", methods=["POST"])
def api_delete_file():
    """
    Called by the Chrome extension when the user clicks 'Delete File'
    in the threat confirmation modal.
    Body: { "path": "<absolute path to file>" }
    """
    data = request.get_json(silent=True) or {}
    filepath = data.get("path", "").strip()

    if not filepath:
        return jsonify({"error": "No path provided"}), 400

    # Safety: only delete files that actually exist and are real files
    if not os.path.isfile(filepath):
        return jsonify({"error": "File not found or not a regular file"}), 404

    try:
        os.remove(filepath)
        return jsonify({"deleted": True, "path": filepath})
    except Exception as e:
        return jsonify({"deleted": False, "error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
