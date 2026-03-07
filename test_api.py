import os
from PIL import Image
import wave
import struct
from PyPDF2 import PdfWriter
from image.stego_system import StegoSystem
from audio_stego import embed_audio, extract_audio
from pdf_stego import embed_pdf, extract_pdf

def test_image():
    print("Testing Image Steganography...")
    img_path = "test_img.png"
    out_path = "test_stego_img.png"
    
    # Create sample image
    img = Image.new('RGB', (100, 100), color = 'red')
    img.save(img_path)
    
    msg = "Secret Image Message!"
    pwd = "password123"
    
    sys = StegoSystem()
    try:
        sys.embed_sequential(img_path, out_path, msg, "length", pwd)
        extracted = sys.auto_extract(out_path, pwd)
        print("Success! Extracted:", extracted)
    except Exception as e:
        print("Image Stego Failed:", e)

def test_audio():
    print("Testing Audio Steganography...")
    aud_path = "test_aud.wav"
    out_path = "test_stego_aud.wav"
    
    # Create sample wav
    with wave.open(aud_path, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        # Write 1 second of silence
        data = bytearray([0] * (44100 * 2))
        wav.writeframes(data)
        
    msg = "Secret Audio Message!"
    pwd = "password123"
    
    try:
        embed_audio(aud_path, out_path, msg, pwd)
        extracted = extract_audio(out_path, pwd)
        print("Success! Extracted:", extracted)
    except Exception as e:
        print("Audio Stego Failed:", e)

def test_pdf():
    print("Testing PDF Steganography...")
    pdf_path = "test_pdf.pdf"
    out_path = "test_stego_pdf.pdf"
    
    # Create sample pdf
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with open(pdf_path, 'wb') as fp:
        writer.write(fp)
        
    msg = "Secret PDF Message!"
    pwd = "password123"
    
    try:
        embed_pdf(pdf_path, out_path, msg, pwd)
        extracted = extract_pdf(out_path, pwd)
        print("Success! Extracted:", extracted)
    except Exception as e:
        print("PDF Stego Failed:", e)

if __name__ == "__main__":
    test_image()
    test_audio()
    test_pdf()
