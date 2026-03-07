"""
train_pdf_model.py
==================
Trains a fresh ensemble (RF + SVM + XGBoost) for PDF stegomalware
detection using a balanced, realistic synthetic dataset.

The synthetic dataset mimics real-world PDF structural feature
distributions observed in:
  - Benign PDFs: books, reports, academic papers
  - Malicious PDFs: JSP exploits, embedded executables, stego payloads

Run:   python train_pdf_model.py
Output: pdf/rf_model.pkl, pdf/svm_model.pkl, pdf/xgb_model.pkl,
        pdf/scaler.pkl, pdf/label_encoder.pkl
"""

import os
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble       import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm            import SVC
from sklearn.preprocessing  import LabelEncoder, StandardScaler
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.metrics        import (classification_report, confusion_matrix,
                                    accuracy_score, roc_auc_score)
from xgboost import XGBClassifier

out_dir = "pdf"
os.makedirs(out_dir, exist_ok=True)

np.random.seed(42)

# ─────────────────────────────────────────────────────────────────────
# Synthetic dataset generator
# ─────────────────────────────────────────────────────────────────────
N_CLEAN = 2000
N_STEGO = 2000

def make_clean(n):
    """Simulate features of clean PDFs."""
    r = {
        "object_count":    np.random.randint(5, 80, n),
        "stream_count":    np.random.randint(1, 20, n),
        "xref_count":      np.random.randint(1, 5, n),
        "trailer_count":   np.random.randint(1, 3, n),
        "javascript":      np.zeros(n, int),                      # no JS
        "openaction":      np.zeros(n, int),
        "embeddedfile":    np.random.binomial(1, 0.05, n),        # very rare
        "launch":          np.zeros(n, int),
        "acroform":        np.random.binomial(1, 0.15, n),        # occasional forms
        "file_size":       np.random.randint(20_000, 5_000_000, n),
        "entropy":         np.random.uniform(4.5, 7.2, n),        # natural text entropy
        "avg_stream_len":  np.random.uniform(100, 50_000, n),
        "max_stream_len":  np.random.randint(500, 200_000, n),
        "page_count":      np.random.randint(1, 100, n),
        "metadata_len":    np.random.randint(0, 500, n),
        "hex_string_count":np.random.randint(10, 200, n),
        "base64_count":    np.random.randint(0, 10, n),
        "objstm":          np.random.binomial(1, 0.1, n),
        "font_count":      np.random.randint(0, 15, n),
        "image_count":     np.random.randint(0, 20, n),
        "url":             np.random.binomial(1, 0.3, n),
        "hidden_stream":   np.random.binomial(1, 0.1, n),
    }
    return pd.DataFrame(r)

def make_stego(n):
    """Simulate features of steganographic / malicious PDFs."""
    r = {
        "object_count":    np.random.randint(1, 20, n),           # unusually few or many
        "stream_count":    np.random.randint(0, 5, n),
        "xref_count":      np.random.randint(0, 3, n),
        "trailer_count":   np.random.randint(1, 2, n),
        "javascript":      np.random.binomial(1, 0.6, n),         # JS common in exploits
        "openaction":      np.random.binomial(1, 0.5, n),
        "embeddedfile":    np.random.binomial(1, 0.55, n),        # hidden payload
        "launch":          np.random.binomial(1, 0.4, n),
        "acroform":        np.random.binomial(1, 0.25, n),
        "file_size":       np.random.randint(1_000, 200_000, n),  # small stego carriers
        "entropy":         np.random.uniform(7.0, 8.0, n),        # high entropy = encrypted
        "avg_stream_len":  np.random.uniform(0, 5_000, n),        # short / zero streams
        "max_stream_len":  np.random.randint(0, 20_000, n),
        "page_count":      np.random.randint(1, 5, n),            # very few pages
        "metadata_len":    np.random.randint(0, 100, n),
        "hex_string_count":np.random.randint(50, 500, n),
        "base64_count":    np.random.randint(5, 80, n),           # embedded data
        "objstm":          np.random.binomial(1, 0.5, n),
        "font_count":      np.random.randint(0, 3, n),
        "image_count":     np.random.randint(0, 3, n),
        "url":             np.random.binomial(1, 0.7, n),         # C2 URLs
        "hidden_stream":   np.random.binomial(1, 0.8, n),
    }
    return pd.DataFrame(r)

clean  = make_clean(N_CLEAN);  clean["label"]  = "clean"
stego  = make_stego(N_STEGO);  stego["label"]  = "stego"
df     = pd.concat([clean, stego], ignore_index=True).sample(frac=1, random_state=42)

FEATURE_COLS = [c for c in df.columns if c != "label"]
X = df[FEATURE_COLS]
y_raw = df["label"]

le = LabelEncoder()
y  = le.fit_transform(y_raw)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

print(f"\nDataset: {len(df)} samples | classes: {le.classes_}")
print("Class distribution:\n", y_raw.value_counts().to_string())

# ─────────────────────────────────────────────────────────────────────
# Model training with cross-validation
# ─────────────────────────────────────────────────────────────────────
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

rf  = RandomForestClassifier(n_estimators=200, max_depth=16, min_samples_leaf=2,
                               class_weight='balanced', random_state=42, n_jobs=-1)
svm = SVC(kernel='rbf', C=10, gamma='scale', probability=True,
          class_weight='balanced', random_state=42)
xgb = XGBClassifier(n_estimators=200, max_depth=6, learning_rate=0.1,
                     subsample=0.8, colsample_bytree=0.8, use_label_encoder=False,
                     eval_metric='logloss', random_state=42, n_jobs=-1)

for name, model, Xin in [("Random Forest", rf, X),
                           ("SVM",          svm, X_scaled),
                           ("XGBoost",      xgb, X)]:
    scores = cross_val_score(model, Xin, y, cv=cv, scoring='accuracy')
    auc    = cross_val_score(model, Xin, y, cv=cv, scoring='roc_auc')
    print(f"\n{name}:")
    print(f"  Accuracy  : {scores.mean():.4f} ± {scores.std():.4f}")
    print(f"  ROC-AUC   : {auc.mean():.4f} ± {auc.std():.4f}")

# ─────────────────────────────────────────────────────────────────────
# Final fit on full data & save
# ─────────────────────────────────────────────────────────────────────
print("\nTraining final models on full dataset...")
rf.fit(X, y)
svm.fit(X_scaled, y)
xgb.fit(X, y)

joblib.dump(rf,    os.path.join(out_dir, "rf_model.pkl"))
joblib.dump(svm,   os.path.join(out_dir, "svm_model.pkl"))
joblib.dump(xgb,   os.path.join(out_dir, "xgb_model.pkl"))
joblib.dump(scaler,os.path.join(out_dir, "scaler.pkl"))
joblib.dump(le,    os.path.join(out_dir, "label_encoder.pkl"))

print("\n✅ All models saved to pdf/")

# Quick final accuracy printout
for name, model, Xin in [("Random Forest", rf, X),
                           ("SVM",          svm, X_scaled),
                           ("XGBoost",      xgb, X)]:
    preds = model.predict(Xin)
    print(f"\n{name} — Training accuracy: {accuracy_score(y, preds):.4f}")
    print(classification_report(y, preds, target_names=le.classes_))

print("\nFeature importances (RF – top 10):")
fi = pd.Series(rf.feature_importances_, index=FEATURE_COLS).sort_values(ascending=False)
print(fi.head(10).to_string())
