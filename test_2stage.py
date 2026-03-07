"""Quick test of the 2-stage pipeline via live API."""
import requests, json

BASE = "http://127.0.0.1:5000"

# Test 1: Clean PDF (no stego payload)
print("=== Test 1: Clean PDF ===")
with open("stego_debug.pdf", "rb") as f:
    r = requests.post(f"{BASE}/api/predict/pdf", files={"file": f})
data = r.json()
print(f"Verdict: {data.get('verdict')}")
print(f"Static:  {data.get('static_verdict')}")
print(f"Dynamic: {data.get('dynamic_verdict')}")
for line in data.get("details", []):
    print(f"  {line}")

# Test 2: Stego-embedded PDF (has payload after EOF)
print("\n=== Test 2: Stego PDF ===")
with open("test_new_embed.pdf", "rb") as f:
    r = requests.post(f"{BASE}/api/predict/pdf", files={"file": f})
data = r.json()
print(f"Verdict: {data.get('verdict')}")
print(f"Static:  {data.get('static_verdict')}")
print(f"Dynamic: {data.get('dynamic_verdict')}")
for line in data.get("details", []):
    print(f"  {line}")
