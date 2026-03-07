"""Quick test for the SHAP fix."""
import sys
sys.path.insert(0, '.')

from pdf_stego import rf, extract_pdf_features, extract_dynamic_features
from explain_xai import compute_shap_pdf
from test_flask_api import create_dummy_pdf

print("Testing SHAP PDF explanation...")
try:
    path = create_dummy_pdf()
    features = extract_pdf_features(path)
    features.update(extract_dynamic_features(path))
    chart_b64, findings = compute_shap_pdf(rf, features)
    print("✅ Success!")
    print("Chart produced:", len(chart_b64) > 0)
    print("Findings:")
    for f in findings:
        print(" -", f)
except Exception as e:
    import traceback
    traceback.print_exc()
    print("❌ Failed:", e)
