"""
Debug PDF embedding and extraction issue.
"""
import traceback
from PyPDF2 import PdfWriter, PdfReader
import io

# ─── Test 1: Basic writer/reader round-trip ───────────────────────────────────
print("=== Test 1: Basic PyPDF2 metadata round-trip ===")
try:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/CustomStegoMessage": "test::hello world"})

    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)

    reader = PdfReader(buf)
    meta = reader.metadata
    print("metadata:", dict(meta) if meta else None)
    print("CustomStegoMessage found:", "/CustomStegoMessage" in (meta or {}))
    if meta and "/CustomStegoMessage" in meta:
        print("Value:", meta["/CustomStegoMessage"])
except Exception as e:
    traceback.print_exc()

# ─── Test 2: Embed to disk and read back ──────────────────────────────────────
print("\n=== Test 2: Embed to disk via pdf_stego ===")
try:
    from pdf_stego import embed_pdf, extract_pdf
    from test_flask_api import create_dummy_pdf

    src = create_dummy_pdf()
    out = "stego_debug.pdf"

    result = embed_pdf(src, out, "Secret message here!", password="mypass123")
    print("embed_pdf returned:", result)

    extracted = extract_pdf(out, password="mypass123")
    print("Extracted (correct pass):", extracted)

    extracted_bad = extract_pdf(out, password="wrongpass")
    print("Extracted (wrong pass):", extracted_bad)

    extracted_no_pass = extract_pdf(out)
    print("Extracted (no pass):", extracted_no_pass)
except Exception as e:
    traceback.print_exc()

# ─── Test 3: Live API endpoint ─────────────────────────────────────────────────
print("\n=== Test 3: Live embed/extract API ===")
try:
    import requests
    from test_flask_api import create_dummy_pdf

    src = create_dummy_pdf()

    with open(src, 'rb') as f:
        r = requests.post("http://127.0.0.1:5000/api/embed/pdf",
                          files={"file": f},
                          data={"message": "Hello PDF world!", "password": "abc123"})
    print("Embed status:", r.status_code)

    if r.status_code == 200:
        # Save stego PDF
        stego_path = "api_stego_test.pdf"
        with open(stego_path, 'wb') as f:
            f.write(r.content)
        print("Stego PDF saved:", stego_path)

        # Now extract
        with open(stego_path, 'rb') as f:
            r2 = requests.post("http://127.0.0.1:5000/api/extract/pdf",
                               files={"file": f},
                               data={"password": "abc123"})
        print("Extract status:", r2.status_code)
        print("Extract response:", r2.json())
    else:
        print("Embed failed - body:", r.text[:500])
except Exception as e:
    traceback.print_exc()
