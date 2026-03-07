"""
pdf_stego.py  –  PDF Steganography + Malware Detection
=======================================================
Embedding strategy: Append a hidden payload AFTER the %%EOF marker.
  - 100% reliable: the PDF spec says readers must stop at %%EOF, so any
    legitimate viewer ignores the hidden bytes.
  - Survives re-save by most tools (bytes appended to raw binary are kept).
  - Password XOR-obfuscation before encoding.

Detection: Ensemble of RF + SVM + XGB trained on 22 structural features.
"""

import os
import re
import math
import base64
import joblib
import pandas as pd
import numpy as np

# ────────────────────────────────────────────────────────────────────
# Model loading
# ────────────────────────────────────────────────────────────────────

rf_model_path  = os.path.join("pdf", "rf_model.pkl")
svm_model_path = os.path.join("pdf", "svm_model.pkl")
xgb_model_path = os.path.join("pdf", "xgb_model.pkl")
scaler_path    = os.path.join("pdf", "scaler.pkl")
le_path        = os.path.join("pdf", "label_encoder.pkl")

models_loaded = False
rf = svm = xgb = scaler = le = None

try:
    rf     = joblib.load(rf_model_path)
    svm    = joblib.load(svm_model_path)
    xgb    = joblib.load(xgb_model_path)
    scaler = joblib.load(scaler_path)
    if os.path.exists(le_path):
        le = joblib.load(le_path)
    else:
        le = joblib.load(os.path.join("pdf", "label_encoder (1).pkl"))
    models_loaded = True
except Exception as e:
    print(f"Warning: Could not load PDF models: {e}")


# ────────────────────────────────────────────────────────────────────
# Feature extraction
# ────────────────────────────────────────────────────────────────────

def extract_pdf_features(file_path: str) -> dict:
    with open(file_path, 'rb') as f:
        raw = f.read()
    text = raw.decode(errors="ignore")

    features = {}
    features["object_count"]   = text.count(" obj")
    features["stream_count"]   = text.count("stream")
    features["xref_count"]     = text.count("xref")
    features["trailer_count"]  = text.count("trailer")
    features["javascript"]     = int("/JavaScript" in text)
    features["openaction"]     = int("/OpenAction" in text)
    features["embeddedfile"]   = int("/EmbeddedFile" in text)
    features["launch"]         = int("/Launch" in text)
    features["acroform"]       = int("/AcroForm" in text)
    features["file_size"]      = len(raw)

    entropy = 0.0
    freq: dict = {}
    for b in raw:
        freq[b] = freq.get(b, 0) + 1
    for cnt in freq.values():
        p = cnt / len(raw)
        entropy -= p * math.log2(p)
    features["entropy"] = entropy

    features["avg_stream_len"] = 0.0
    features["max_stream_len"] = 0
    streams = re.findall(rb"stream(.*?)endstream", raw, re.S)
    if streams:
        lengths = [len(s) for s in streams]
        features["avg_stream_len"] = float(sum(lengths)) / len(lengths)
        features["max_stream_len"] = max(lengths)

    features["hex_string_count"] = text.count("<")
    features["base64_count"]     = len(re.findall(r"[A-Za-z0-9+/]{40,}", text))
    features["objstm"]           = int("/ObjStm" in text)
    features["font_count"]       = text.count("/Font")
    features["image_count"]      = text.count("/Image")
    features["metadata_len"]     = 0
    features["page_count"]       = 0

    # ── EOF steganography fingerprinting ──────────────────────────────
    eof_idx = raw.rfind(b'%%EOF')
    if eof_idx != -1:
        after_eof = raw[eof_idx + 5:].strip()
        features["bytes_after_eof"]     = len(after_eof)
        features["eof_stego_detected"]  = int(b"%%SGSM:" in after_eof or len(after_eof) > 10)
    else:
        features["bytes_after_eof"]    = 0
        features["eof_stego_detected"] = 0

    return features


def extract_dynamic_features(file_path: str) -> dict:
    with open(file_path, 'rb') as f:
        text = f.read().decode(errors="ignore")
    return {
        "javascript":    int("/JavaScript"  in text),
        "openaction":    int("/OpenAction"  in text),
        "launch":        int("/Launch"      in text),
        "embeddedfile":  int("/EmbeddedFile" in text),
        "acroform":      int("/AcroForm"    in text),
        "objstm":        int("/ObjStm"      in text),
        "url":           int("http"         in text),
        "hidden_stream": int("stream" in text and "endstream" in text),
    }


# ────────────────────────────────────────────────────────────────────
# Prediction
# ────────────────────────────────────────────────────────────────────

def predict_pdf(file_path: str) -> str:
    if not models_loaded:
        return "ERROR: Models not loaded"
    try:
        features = extract_pdf_features(file_path)
        features.update(extract_dynamic_features(file_path))

        expected_order = (
            list(rf.feature_names_in_)
            if hasattr(rf, 'feature_names_in_')
            else list(features.keys())
        )
        for col in expected_order:
            if col not in features:
                features[col] = 0

        X = pd.DataFrame([features])[expected_order]

        rf_pred  = rf.predict(X)
        svm_pred = svm.predict(scaler.transform(X))
        xgb_pred = xgb.predict(X)

        preds = [rf_pred[0], svm_pred[0], xgb_pred[0]]
        final_vote  = max(set(preds), key=preds.count)
        final_label = le.inverse_transform([final_vote])[0].upper()

        # ── Rule-based override: check for bytes after %%EOF ────────────────
        # The model may be unaware of EOF-appended steganography.
        # Regardless of model output, if there is ANY payload after EOF,
        # override to SUSPICIOUS so it is never silently missed.
        with open(file_path, 'rb') as _f:
            _raw = _f.read()
        eof_pos = _raw.rfind(b'%%EOF')
        if eof_pos != -1:
            after_eof = _raw[eof_pos + 5:].strip()
            if len(after_eof) > 5:           # more than whitespace
                return "SUSPICIOUS"          # hidden payload detected, behaviour unclear

        return final_label

    except Exception as e:
        import traceback; traceback.print_exc()
        return "ERROR: Prediction Failed"


# ────────────────────────────────────────────────────────────────────
# EOF-marker steganography  (reliable, parser-independent)
# ────────────────────────────────────────────────────────────────────

_STEGO_TAG = b"%%SGSM:"   # StegoGuard Secret Message tag
_STEGO_END = b":SMGSG%%"  # end sentinel

def _xor_bytes(data: bytes, key: str) -> bytes:
    """XOR-obfuscate bytes with a repeating key string."""
    if not key:
        return data
    kb = key.encode()
    return bytes(b ^ kb[i % len(kb)] for i, b in enumerate(data))

def embed_pdf(input_path: str, output_path: str, message: str, password: str = "") -> bool:
    """
    Append the hidden message AFTER the last %%EOF marker.
    Layout appended to file:
        \\n%%SGSM:<base64(xor(message,password))>:SMGSG%%\\n
    """
    with open(input_path, 'rb') as f:
        original = f.read()

    # Ensure file ends at last %%EOF (strip any pre-existing stego payload)
    eof_idx = original.rfind(b'%%EOF')
    if eof_idx == -1:
        raise ValueError("Not a valid PDF: no %%EOF marker found.")
    clean = original[:eof_idx + 5]  # keep up to and including %%EOF

    msg_bytes = message.encode('utf-8')
    obfuscated = _xor_bytes(msg_bytes, password)
    encoded    = base64.b64encode(obfuscated)

    payload = b"\n" + _STEGO_TAG + encoded + _STEGO_END + b"\n"

    with open(output_path, 'wb') as f:
        f.write(clean + payload)

    return True


def extract_pdf(file_path: str, password: str = "") -> str:
    """
    Extract and decode the hidden message appended after %%EOF.
    """
    with open(file_path, 'rb') as f:
        data = f.read()

    tag_pos = data.rfind(_STEGO_TAG)
    end_pos = data.rfind(_STEGO_END)

    if tag_pos == -1 or end_pos == -1 or end_pos <= tag_pos:
        return "No stego message found in this PDF."

    encoded = data[tag_pos + len(_STEGO_TAG): end_pos]
    try:
        obfuscated = base64.b64decode(encoded)
        msg_bytes  = _xor_bytes(obfuscated, password)
        return msg_bytes.decode('utf-8')
    except Exception as e:
        return f"Extraction failed (wrong password or corrupt payload): {e}"
