"""
docx_stego.py — DOCX Steganography Detection Module
=====================================================
Provides:
  - Static feature extraction: file_size, text_length, entropy, suspicious_words
    → loaded from docx/docx_static_model.pkl (RandomForest, labels 0/1)
  - Dynamic feature extraction: macro_presence, external_links, suspicious_keywords
    → loaded from docx/dynamic_docx_model.pkl (RandomForest, labels 0/1)
  - predict_docx(filepath)  → static verdict + details + features
  - embed_docx / extract_docx  → XOR + comment-channel steganography
"""

import os
import re
import math
import zipfile
import numpy as np
import pandas as pd
import joblib
from io import BytesIO

# ─── Model paths ─────────────────────────────────────────────────────────────
_DIR = os.path.join(os.path.dirname(__file__), "docx")

STATIC_MODEL_PATH  = os.path.join(_DIR, "docx_static_model.pkl")
DYNAMIC_MODEL_PATH = os.path.join(_DIR, "dynamic_docx_model.pkl")

# Feature schemas (must match what each trained model expects)
STATIC_FEATURE_NAMES  = ["file_size", "text_length", "entropy", "suspicious_words"]
DYNAMIC_FEATURE_NAMES = ["macro_presence", "external_links", "suspicious_keywords"]

# Kept for XAI backward-compat (SHAP uses this)
FEATURE_NAMES = STATIC_FEATURE_NAMES

# ─── Suspicious keyword list ──────────────────────────────────────────────────
_SUSPICIOUS_STATIC_WORDS = [
    "payload", "exploit", "shellcode", "malware", "backdoor",
    "exec", "eval", "system", "cmd", "powershell",
    "base64", "decode", "reverse", "shell", "stego",
    "hidden", "inject", "overflow", "rootkit",
]

_SUSPICIOUS_DYNAMIC_KEYWORDS = [
    "macro", "vba", "script", "autoopen", "document_open",
    "shell", "powershell", "exec", "run", "cmd",
    "download", "http", "ftp", "socket", "connect",
    "exploit", "payload", "shellcode", "inject", "bypass",
]


# ─── Shannon entropy ──────────────────────────────────────────────────────────
def _shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    freq: dict = {}
    for b in data:
        freq[b] = freq.get(b, 0) + 1
    total = len(data)
    entropy = 0.0
    for cnt in freq.values():
        p = cnt / total
        entropy -= p * math.log2(p)
    return entropy


# ─── Static feature extraction ───────────────────────────────────────────────

def extract_static_features(filepath: str) -> dict:
    """
    Extract the 4 static features expected by docx_static_model.pkl:
      - file_size        : file size in bytes
      - text_length      : total extracted text length from all XML parts
      - entropy          : Shannon entropy of the entire file bytes
      - suspicious_words : count of suspicious keyword occurrences in extracted text
    """
    feats: dict = {name: 0 for name in STATIC_FEATURE_NAMES}

    # file_size
    try:
        feats["file_size"] = os.path.getsize(filepath)
    except Exception:
        pass

    # entropy (over whole file binary)
    try:
        with open(filepath, "rb") as f:
            raw = f.read()
        feats["entropy"] = round(_shannon_entropy(raw), 6)
    except Exception:
        raw = b""

    # text_length + suspicious_words (from DOCX XML text content)
    all_text = ""
    try:
        with zipfile.ZipFile(filepath, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".xml") or name.endswith(".rels"):
                    try:
                        part = zf.read(name).decode(errors="ignore")
                        # Strip XML tags to get plain text
                        text = re.sub(r"<[^>]+>", " ", part)
                        all_text += text + " "
                    except Exception:
                        pass
    except Exception:
        pass

    feats["text_length"] = len(all_text)
    feats["suspicious_words"] = sum(
        len(re.findall(r"\b" + re.escape(kw) + r"\b", all_text, re.I))
        for kw in _SUSPICIOUS_STATIC_WORDS
    )

    return feats


def extract_dynamic_features(filepath: str) -> dict:
    """
    Extract the 3 dynamic features expected by dynamic_docx_model.pkl:
      - macro_presence      : 1 if any VBA/macro content exists, 0 otherwise
      - external_links      : count of external URLs / TargetMode=External rels
      - suspicious_keywords : count of dynamic-risk keyword hits across all XML
    """
    feats: dict = {name: 0 for name in DYNAMIC_FEATURE_NAMES}

    all_text = ""
    try:
        with zipfile.ZipFile(filepath, "r") as zf:
            names = zf.namelist()

            # macro_presence: VBA project binary
            feats["macro_presence"] = int(
                any("vbaProject" in n or n.endswith(".bin") for n in names)
            )

            for name in names:
                try:
                    part = zf.read(name).decode(errors="ignore")
                    text = re.sub(r"<[^>]+>", " ", part)
                    all_text += text + " "
                except Exception:
                    pass

            # external_links: TargetMode="External" in .rels files
            ext_rels = re.findall(r'TargetMode="External"', all_text, re.I)
            # Also count URLs
            urls = re.findall(r'https?://[^\s"\'<>]+', all_text)
            feats["external_links"] = len(ext_rels) + len(urls)

    except Exception:
        pass

    # suspicious_keywords across all content
    feats["suspicious_keywords"] = sum(
        len(re.findall(r"\b" + re.escape(kw) + r"\b", all_text, re.I))
        for kw in _SUSPICIOUS_DYNAMIC_KEYWORDS
    )

    return feats


# For backward-compat imports from app_combined.py
def extract_docx_features(filepath: str) -> dict:
    """Alias: returns static features (matches FEATURE_NAMES / STATIC_FEATURE_NAMES)."""
    return extract_static_features(filepath)


# ─── Lazy model loading ───────────────────────────────────────────────────────

rf_model      = None   # static model
dynamic_model = None   # dynamic model
# No scaler/label_encoder needed since models use raw features and int labels


def _load_models():
    global rf_model, dynamic_model
    if rf_model is not None:
        return
    try:
        rf_model = joblib.load(STATIC_MODEL_PATH)
        print(f"[DOCX] Loaded static model from {STATIC_MODEL_PATH}")
    except Exception as e:
        print(f"[DOCX] WARNING: Could not load static model: {e}")
    try:
        dynamic_model = joblib.load(DYNAMIC_MODEL_PATH)
        print(f"[DOCX] Loaded dynamic model from {DYNAMIC_MODEL_PATH}")
    except Exception as e:
        print(f"[DOCX] WARNING: Could not load dynamic model: {e}")


# ─── Prediction ──────────────────────────────────────────────────────────────

def _label(pred_enc) -> str:
    """Map class label (0 or 1, or string) to CLEAN / STEGO."""
    try:
        return "STEGO" if int(pred_enc) == 1 else "CLEAN"
    except Exception:
        return str(pred_enc).upper()


def predict_docx(filepath: str) -> tuple:
    """
    Static prediction using docx_static_model.pkl.

    Returns:
        verdict  : "STEGO" or "CLEAN"
        details  : list of human-readable explanation strings
        features : dict of extracted static features
    """
    _load_models()
    features = extract_static_features(filepath)

    if rf_model is None:
        return "UNKNOWN", ["⚠️  Static model not loaded."], features

    X = pd.DataFrame([features])[STATIC_FEATURE_NAMES]
    pred_enc  = rf_model.predict(X)[0]
    verdict   = _label(pred_enc)
    proba     = rf_model.predict_proba(X)[0]
    confidence = float(np.max(proba)) * 100

    details = [f"Static RF confidence: {confidence:.1f}% → {verdict}"]

    if features["suspicious_words"] > 0:
        details.append(f"⚠️  {features['suspicious_words']} suspicious keyword(s) found in document text.")
    if features["entropy"] > 6.5:
        details.append(f"⚠️  High file entropy ({features['entropy']:.3f}) — may indicate compressed/encrypted payload.")
    if features["file_size"] > 500_000:
        details.append(f"ℹ️  Large file size ({features['file_size']:,} bytes) — unusual for plain DOCX.")
    if not details[1:]:
        details.append("✅  No anomalous static indicators detected.")

    return verdict, details, features


def predict_docx_dynamic(filepath: str) -> tuple:
    """
    Dynamic prediction using dynamic_docx_model.pkl.

    Returns:
        verdict      : "STEGO" or "CLEAN"
        reason_text  : human-readable reason string
        features     : dict of extracted dynamic features
    """
    _load_models()
    features = extract_dynamic_features(filepath)

    if dynamic_model is None:
        return "UNKNOWN", "Dynamic model not loaded.", features

    X = pd.DataFrame([features])[DYNAMIC_FEATURE_NAMES]
    pred_enc  = dynamic_model.predict(X)[0]
    verdict   = _label(pred_enc)
    proba     = dynamic_model.predict_proba(X)[0]
    confidence = float(np.max(proba)) * 100

    reasons = [f"Dynamic RF confidence: {confidence:.1f}% → {verdict}"]
    if features["macro_presence"]:
        reasons.append("🚨 VBA/macro content detected (vbaProject.bin present).")
    if features["external_links"] > 0:
        reasons.append(f"⚠️  {features['external_links']} external URL/relationship(s) found.")
    if features["suspicious_keywords"] > 0:
        reasons.append(f"⚠️  {features['suspicious_keywords']} suspicious dynamic keyword(s) in document.")
    if len(reasons) == 1:
        reasons.append("✅  No macro, external links, or suspicious runtime keywords detected.")

    return verdict, "; ".join(reasons), features


# ─── Embed / Extract ─────────────────────────────────────────────────────────

_STEGO_MARKER = b"<!--STEGO:"
_STEGO_END    = b":STEGO-->"


def embed_docx(input_path: str, output_path: str, message: str, password: str = "") -> None:
    """
    Embed a hidden message into a DOCX file via a comment in word/document.xml.
    Payload is XOR-encoded with the password and stored as hex.
    """
    key = password.encode() if password else b"\x42"
    msg_bytes = message.encode()
    encoded = bytes(b ^ key[i % len(key)] for i, b in enumerate(msg_bytes))
    hex_payload = encoded.hex().encode()

    with zipfile.ZipFile(input_path, "r") as zin:
        names = zin.namelist()
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for name in names:
                data = zin.read(name)
                if name == "word/document.xml":
                    tag = _STEGO_MARKER + hex_payload + _STEGO_END
                    data = data.replace(b"</w:body>", tag + b"</w:body>", 1)
                zout.writestr(name, data)

    with open(output_path, "wb") as f:
        f.write(buf.getvalue())


def extract_docx(filepath: str, password: str = "") -> str:
    """
    Extract a hidden message from a DOCX file.
    Returns the decoded message, or empty string if none found.
    """
    key = password.encode() if password else b"\x42"
    try:
        with zipfile.ZipFile(filepath, "r") as zf:
            doc_xml = zf.read("word/document.xml")
        start = doc_xml.find(_STEGO_MARKER)
        end   = doc_xml.find(_STEGO_END)
        if start == -1 or end == -1:
            return ""
        hex_payload = doc_xml[start + len(_STEGO_MARKER):end].decode(errors="ignore")
        raw = bytes.fromhex(hex_payload)
        return bytes(b ^ key[i % len(key)] for i, b in enumerate(raw)).decode(errors="replace")
    except Exception:
        return ""


# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python docx_stego.py predict <file.docx>")
        print("       python docx_stego.py predict_dynamic <file.docx>")
        sys.exit(1)

    cmd  = sys.argv[1]
    path = sys.argv[2]

    if cmd == "predict":
        v, d, _ = predict_docx(path)
        print(f"Verdict: {v}")
        for line in d:
            print(f"  {line}")
    elif cmd == "predict_dynamic":
        v, reason, feats = predict_docx_dynamic(path)
        print(f"Verdict: {v}")
        print(f"Reason : {reason}")
        print(f"Features: {feats}")
    else:
        print("Unknown command.")
