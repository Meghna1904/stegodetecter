import requests
from PIL import Image
import io, wave
from test_flask_api import create_dummy_pdf, create_dummy_audio

BASE = "http://127.0.0.1:5000/api/explain"

def create_img():
    img = Image.new('RGB', (128, 128), color=(100, 150, 200))
    p = "dummy_img.png"
    img.save(p)
    return p

def test(ft, path):
    print(f"\n--- Testing {ft.upper()} explain ---")
    with open(path, 'rb') as f:
        r = requests.post(f"{BASE}/{ft}", files={"file": f})
    print("Status:", r.status_code)
    try:
        j = r.json()
        print("verdict:", j.get("verdict"))
        print("confidence:", j.get("confidence"))
        print("method:", j.get("method"))
        has_heatmap = bool(j.get("heatmap"))
        has_chart   = bool(j.get("chart"))
        print("heatmap:", has_heatmap, "  chart:", has_chart)
        print("findings:", j.get("findings", [])[:2])
    except Exception as e:
        print("Parse error:", e, r.text[:200])

test("image", create_img())
test("pdf",   create_dummy_pdf())
test("audio", create_dummy_audio())
