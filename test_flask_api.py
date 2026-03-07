import requests
import os
from PyPDF2 import PdfWriter
import wave

PORT = 5000
BASE_URL = f"http://127.0.0.1:{PORT}/api"

def create_dummy_pdf():
    pdf_path = "dummy_test.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with open(pdf_path, 'wb') as fp:
        writer.write(fp)
    return pdf_path

def create_dummy_audio():
    aud_path = "dummy_test.wav"
    with wave.open(aud_path, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        data = bytearray([0] * (44100 * 2))
        wav.writeframes(data)
    return aud_path

def test_endpoint(endpoint, file_path, file_type, extra_data=None):
    url = f"{BASE_URL}/{endpoint}/{file_type}"
    print(f"Testing {url} with {file_path}")
    
    with open(file_path, 'rb') as f:
        files = {'file': f}
        data = extra_data or {}
        try:
            response = requests.post(url, files=files, data=data)
            print(f"Status: {response.status_code}")
            try:
                print(f"Response JSON: {response.json()}")
            except:
                print(f"Response Text: {response.text[:200]}")
        except Exception as e:
            print(f"Request failed: {e}")

if __name__ == "__main__":
    pdf_path = create_dummy_pdf()
    aud_path = create_dummy_audio()
    
    # Test Prediction
    test_endpoint("predict", pdf_path, "pdf")
    test_endpoint("predict", aud_path, "audio")
    
    # Test Embed
    test_endpoint("embed", pdf_path, "pdf", {"message": "hello", "password": "pass"})
    test_endpoint("embed", aud_path, "audio", {"message": "hello", "password": "pass"})
    
    import time
    time.sleep(1)
    
    # Test Extract with the generated files
    stego_pdf = "uploads/stego_" + os.path.basename(pdf_path)
    if os.path.exists(stego_pdf):
        test_endpoint("extract", stego_pdf, "pdf", {"password": "pass"})
        
    stego_aud = "uploads/stego_" + os.path.basename(aud_path)
    if os.path.exists(stego_aud):
        test_endpoint("extract", stego_aud, "audio", {"password": "pass"})
