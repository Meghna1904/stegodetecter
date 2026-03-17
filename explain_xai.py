"""
explain_xai.py  – Explainable AI module for StegoGuard
Provides:
  - Grad-CAM heatmap  (image CNN)
  - SHAP feature importance (PDF ensemble)
  - LIME feature importance (audio RF)
"""

import os
import io
import base64
import numpy as np
import joblib
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import cv2
import torch
import torch.nn.functional as F
from PIL import Image
from torchvision import transforms

# ─────────────────────────────────────────────────────────────────────
# Grad-CAM for the image CNN
# ─────────────────────────────────────────────────────────────────────

class GradCAMHook:
    """Registers forward + backward hooks on a target Conv2d layer."""

    def __init__(self, model, target_layer):
        self.model = model
        self.activations = None
        self.gradients = None
        self._fwd = target_layer.register_forward_hook(self._fwd_hook)
        self._bwd = target_layer.register_backward_hook(self._bwd_hook)

    def _fwd_hook(self, module, input, output):
        self.activations = output.detach()

    def _bwd_hook(self, module, grad_input, grad_output):
        self.gradients = grad_output[0].detach()

    def remove(self):
        self._fwd.remove()
        self._bwd.remove()


def compute_gradcam(model, image_path: str) -> tuple[str, float, list[str]]:
    """
    Returns:
        heatmap_b64 : base-64 PNG of the overlaid heatmap
        confidence  : float 0-1
        findings    : list of human-readable strings
    """
    transform = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.ToTensor()
    ])
    img_pil = Image.open(image_path).convert("RGB")
    img_tensor = transform(img_pil).unsqueeze(0)  # (1,3,256,256)

    # Hook the last residual / conv layer
    target_layer = model.conv2  # last Conv2d before pooling
    hook = GradCAMHook(model, target_layer)

    model.zero_grad()
    model.eval()
    output = model(img_tensor)
    prob = torch.sigmoid(output).item()

    # Backprop to get gradients w.r.t. target layer
    output.backward(torch.ones_like(output))
    hook.remove()

    # Global-average-pool the gradients → per-channel weights
    weights = hook.gradients.mean(dim=[2, 3], keepdim=True)  # (1,C,1,1)
    cam = (weights * hook.activations).sum(dim=1).squeeze()   # (H,W)
    cam = F.relu(torch.tensor(cam.numpy())).numpy()
    cam = cv2.resize(cam, (256, 256))

    # Normalise to 0-255
    if cam.max() > 0:
        cam = (cam - cam.min()) / (cam.max() - cam.min())
    cam_uint8 = np.uint8(255 * cam)

    # Colormap overlay
    heatmap_color = cv2.applyColorMap(cam_uint8, cv2.COLORMAP_JET)
    heatmap_color = cv2.cvtColor(heatmap_color, cv2.COLOR_BGR2RGB)

    orig = np.array(img_pil.resize((256, 256))).astype(np.float32)
    overlay = (0.55 * orig + 0.45 * heatmap_color).astype(np.uint8)

    # Encode as base64
    buf = io.BytesIO()
    Image.fromarray(overlay).save(buf, format="PNG")
    heatmap_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    # ── Human-readable findings ──
    suspicious_pct = float(np.sum(cam > 0.6) / cam.size * 100)
    findings = []
    if prob >= 0.8:
        findings.append(f"🔴 HIGH confidence stego signal detected (p={prob:.3f}).")
    elif prob >= 0.5:
        findings.append(f"🟠 MODERATE stego signal detected (p={prob:.3f}).")
    else:
        findings.append(f"🟢 LOW stego signal – file appears clean (p={prob:.3f}).")

    findings.append(f"🔥 Grad-CAM highlights {suspicious_pct:.1f}% of pixels as suspicious.")

    peak_row, peak_col = np.unravel_index(np.argmax(cam), cam.shape)
    findings.append(f"📍 Peak anomaly region at pixel ({peak_col}, {peak_row}) in the 256×256 scaled image.")

    if suspicious_pct > 15:
        findings.append("⚠️  High noise anomaly in pixel clusters — consistent with LSB payload injection.")
    if suspicious_pct > 30:
        findings.append("🚨 Large suspicious region detected — possible sequential or 2-bit LSB embedding.")

    return heatmap_b64, prob, findings


# ─────────────────────────────────────────────────────────────────────
# SHAP for PDF ensemble (Tree-based → TreeExplainer)
# ─────────────────────────────────────────────────────────────────────

def compute_shap_pdf(rf_model, feature_dict: dict) -> tuple[str, list[str]]:
    """
    Returns:
        chart_b64 : base-64 PNG bar chart of feature contributions
        findings  : human-readable list
    """
    try:
        import shap
        expected_order = list(rf_model.feature_names_in_) if hasattr(rf_model, 'feature_names_in_') else list(feature_dict.keys())
        for col in expected_order:
            if col not in feature_dict:
                feature_dict[col] = 0
        X = pd.DataFrame([feature_dict])[expected_order]

        explainer = shap.TreeExplainer(rf_model)
        shap_vals = explainer.shap_values(X)

        # ── Normalize SHAP output across all versions ──────────────────
        # Old shap  : list of [n_samples × n_features] per class → pick class-1
        # New shap  : ndarray (n_samples, n_features, n_classes)  → pick class-1
        # Binary RF : ndarray (n_samples, n_features)  – single array
        sv: np.ndarray
        if isinstance(shap_vals, list):
            # list[0] = CLEAN contributions, list[1] = STEGO contributions
            arr = np.array(shap_vals[1] if len(shap_vals) > 1 else shap_vals[0])
            sv = arr[0] if arr.ndim == 2 else arr.flatten()
        else:
            arr = np.array(shap_vals)
            if arr.ndim == 3:
                # (n_samples, n_features, n_classes) → class-1 for sample-0
                sv = arr[0, :, 1]
            elif arr.ndim == 2:
                # (n_samples, n_features) → sample-0
                sv = arr[0]
            else:
                sv = arr.flatten()

        sv = sv.astype(float)   # ensure plain float64, never object dtype
        feature_names = list(expected_order)
        sorted_idx = np.argsort(np.abs(sv))[::-1][:10]  # top-10

        fig, ax = plt.subplots(figsize=(8, 4))
        fig.patch.set_facecolor('#0d121c')
        ax.set_facecolor('#0d121c')
        colors = ['#ff3366' if float(sv[i]) > 0 else '#00e1ff' for i in sorted_idx]
        ax.barh(
            [feature_names[i] for i in sorted_idx[::-1]],
            [float(sv[i]) for i in sorted_idx[::-1]],
            color=[colors[len(sorted_idx) - 1 - j] for j in range(len(sorted_idx))],
            edgecolor='none', height=0.6
        )
        ax.axvline(0, color='white', alpha=0.2, linewidth=0.8)
        ax.set_xlabel("SHAP Value (contribution to Stego prediction)", color='#a0aec0', fontsize=9)
        ax.tick_params(colors='#a0aec0', labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title("PDF Feature Contributions (SHAP)", color='white', fontweight='bold', fontsize=12)
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
        plt.close(fig)
        chart_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        # Findings
        top_feature = feature_names[sorted_idx[0]]
        top_val = float(sv[sorted_idx[0]])
        findings = [
            f"📊 SHAP analysis used the trained Random Forest with {len(feature_names)} PDF structural features.",
            f"🔑 Most influential feature: `{top_feature}` (SHAP={top_val:+.3f}).",
        ]
        positive = [feature_names[i] for i in sorted_idx if float(sv[i]) > 0]
        if positive:
            findings.append(f"🔴 Stego-pushing features: {', '.join(positive[:4])}.")
        negative = [feature_names[i] for i in sorted_idx if float(sv[i]) < 0]
        if negative:
            findings.append(f"🟢 Clean-pushing features: {', '.join(negative[:4])}.")

        return chart_b64, findings

    except Exception as e:
        import traceback; traceback.print_exc()
        return "", [f"SHAP analysis failed: {e}"]


# ─────────────────────────────────────────────────────────────────────
# LIME for Audio (tabular)
# ─────────────────────────────────────────────────────────────────────

def compute_lime_audio(rf_model, mfcc_features: np.ndarray) -> tuple[str, list[str]]:
    """
    Returns:
        chart_b64 : base-64 PNG bar chart of LIME feature weights
        findings  : human-readable list
    """
    try:
        from lime.lime_tabular import LimeTabularExplainer
        import warnings
        warnings.filterwarnings('ignore')

        # We need a "training data" placeholder for LIME – we just use random noise around the sample
        np.random.seed(42)
        training_data = np.random.randn(500, len(mfcc_features)) * 0.5 + mfcc_features

        feature_names = [f"MFCC_{i+1}" for i in range(len(mfcc_features))]

        def predict_fn(X):
            proba = rf_model.predict_proba(X)
            return proba

        explainer = LimeTabularExplainer(
            training_data,
            feature_names=feature_names,
            class_names=['Clean', 'Stego'],
            mode='classification',
            random_state=42,
        )
        exp = explainer.explain_instance(
            mfcc_features,
            predict_fn,
            num_features=10,
            num_samples=300,
        )

        explanation = exp.as_list(label=1)  # contributions for Stego class
        explanation.sort(key=lambda x: abs(x[1]), reverse=True)

        feat_names_sorted = [e[0] for e in explanation]
        feat_values = [e[1] for e in explanation]

        fig, ax = plt.subplots(figsize=(8, 4))
        fig.patch.set_facecolor('#0d121c')
        ax.set_facecolor('#0d121c')
        colors = ['#ff3366' if v > 0 else '#00e1ff' for v in feat_values[::-1]]
        ax.barh(feat_names_sorted[::-1], feat_values[::-1], color=colors, edgecolor='none', height=0.6)
        ax.axvline(0, color='#ffffff30', linewidth=0.8)
        ax.set_xlabel("LIME Weight (contribution to Stego prediction)", color='#a0aec0', fontsize=9)
        ax.tick_params(colors='#a0aec0', labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title("Audio MFCC Feature Contributions (LIME)", color='white', fontweight='bold', fontsize=12)
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
        plt.close(fig)
        chart_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        findings = [
            f"🎵 LIME analysis over 10 MFCC frequency-band features.",
        ]
        pos = [(n, v) for n, v in explanation if v > 0]
        neg = [(n, v) for n, v in explanation if v < 0]
        if pos:
            findings.append(f"🔴 Most suspicious band: {pos[0][0]} (weight={pos[0][1]:+.3f}) — abnormal energy distribution.")
        if neg:
            findings.append(f"🟢 Cleanest band: {neg[0][0]} (weight={neg[0][1]:+.3f}) — natural audio characteristics.")
        if len(pos) > len(neg):
            findings.append("⚠️  Majority of MFCC bands show anomalous energy patterns — LSB injection suspected.")
        else:
            findings.append("✅ Audio spectral profile appears normal — low probability of steganographic content.")

        return chart_b64, findings

    except Exception as e:
        import traceback; traceback.print_exc()
        return "", [f"LIME analysis failed: {e}"]


# ─────────────────────────────────────────────────────────────────────
# SHAP for DOCX structural RF model
# ─────────────────────────────────────────────────────────────────────

def compute_shap_docx(rf_model, feature_dict: dict) -> tuple:
    """
    Returns:
        chart_b64 : base-64 PNG bar chart of SHAP feature contributions
        findings  : human-readable list
    """
    try:
        import shap
        from docx_stego import FEATURE_NAMES

        # Ensure all expected columns are present
        for col in FEATURE_NAMES:
            if col not in feature_dict:
                feature_dict[col] = 0

        X = pd.DataFrame([feature_dict])[FEATURE_NAMES]

        explainer = shap.TreeExplainer(rf_model)
        shap_vals = shap.TreeExplainer(rf_model).shap_values(X)

        # Normalise SHAP output (same logic as compute_shap_pdf)
        sv: np.ndarray
        if isinstance(shap_vals, list):
            arr = np.array(shap_vals[1] if len(shap_vals) > 1 else shap_vals[0])
            sv = arr[0] if arr.ndim == 2 else arr.flatten()
        else:
            arr = np.array(shap_vals)
            if arr.ndim == 3:
                sv = arr[0, :, 1]
            elif arr.ndim == 2:
                sv = arr[0]
            else:
                sv = arr.flatten()

        sv = sv.astype(float)
        feature_names = list(FEATURE_NAMES)
        sorted_idx = np.argsort(np.abs(sv))[::-1][:10]  # top-10

        fig, ax = plt.subplots(figsize=(8, 4))
        fig.patch.set_facecolor('#0d121c')
        ax.set_facecolor('#0d121c')
        colors = ['#ff3366' if float(sv[i]) > 0 else '#00e1ff' for i in sorted_idx]
        ax.barh(
            [feature_names[i] for i in sorted_idx[::-1]],
            [float(sv[i]) for i in sorted_idx[::-1]],
            color=[colors[len(sorted_idx) - 1 - j] for j in range(len(sorted_idx))],
            edgecolor='none', height=0.6
        )
        ax.axvline(0, color='white', alpha=0.2, linewidth=0.8)
        ax.set_xlabel("SHAP Value (contribution to Stego prediction)", color='#a0aec0', fontsize=9)
        ax.tick_params(colors='#a0aec0', labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title("DOCX Structural Feature Contributions (SHAP)", color='white', fontweight='bold', fontsize=12)
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
        plt.close(fig)
        chart_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        # Human-readable findings
        top_feature = feature_names[sorted_idx[0]]
        top_val = float(sv[sorted_idx[0]])
        findings = [
            f"📊 SHAP analysis used the DOCX Random Forest with {len(feature_names)} structural features.",
            f"🔑 Most influential feature: `{top_feature}` (SHAP={top_val:+.3f}).",
        ]
        positive = [feature_names[i] for i in sorted_idx if float(sv[i]) > 0]
        if positive:
            findings.append(f"🔴 Stego-pushing features: {', '.join(positive[:4])}.")
        negative = [feature_names[i] for i in sorted_idx if float(sv[i]) < 0]
        if negative:
            findings.append(f"🟢 Clean-pushing features: {', '.join(negative[:4])}.")

        # Extra interpretive context
        if 'hidden_text_markers' in positive:
            findings.append("⚠️  Hidden text (w:vanish) is a strong indicator of payload concealment.")
        if 'extra_field_total_bytes' in positive:
            findings.append("⚠️  Excess ZIP extra-field bytes suggest metadata-channel steganography.")
        if 'max_attr_entropy' in positive:
            findings.append("⚠️  High XML attribute entropy may indicate a base64-encoded payload.")
        if 'has_macros' in positive or 'has_vba' in positive:
            findings.append("🚨  VBA/macro presence is a critical stegomalware delivery indicator.")

        return chart_b64, findings

    except Exception as e:
        import traceback; traceback.print_exc()
        return "", [f"SHAP (DOCX) analysis failed: {e}"]

