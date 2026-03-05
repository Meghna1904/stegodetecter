import os
import numpy as np
from PIL import Image
import hashlib
import random
import struct
from flask import Flask, request, render_template

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)

# -----------------------
# DECRYPTION
# -----------------------

def decrypt_message(encrypted_bytes, password):
    key = hashlib.sha256(password.encode()).digest()
    decrypted = bytearray()

    for i, byte in enumerate(encrypted_bytes):
        decrypted.append(byte ^ key[i % len(key)])

    return decrypted.decode(errors="ignore")

# -----------------------
# BIT CONVERSION
# -----------------------

def bits_to_bytes(bit_string):
    return bytes(int(bit_string[i:i+8], 2)
                 for i in range(0, len(bit_string), 8))

# -----------------------
# SEQUENTIAL EXTRACTION
# -----------------------

def extract_lsb_sequential(image_path, password=""):

    img = Image.open(image_path).convert("RGB")
    data = np.array(img)
    flat = data.flatten()

    # First extract 32 bits (4 bytes) for length
    length_bits = ""
    for i in range(32):
        length_bits += str(flat[i] & 1)

    length_bytes = bits_to_bytes(length_bits)
    message_length = struct.unpack(">I", length_bytes)[0]

    # Now extract actual message bits
    total_message_bits = message_length * 8
    message_bits = ""

    for i in range(32, 32 + total_message_bits):
        message_bits += str(flat[i] & 1)

    message_bytes = bits_to_bytes(message_bits)

    if password:
        return decrypt_message(message_bytes, password)
    else:
        return message_bytes.decode(errors="ignore")

# -----------------------
# RANDOM EXTRACTION
# -----------------------

def extract_lsb_random(image_path, password):

    img = Image.open(image_path).convert("RGB")
    data = np.array(img)
    flat = data.flatten()

    random.seed(password)
    indices = list(range(len(flat)))
    random.shuffle(indices)

    # Extract length first (32 bits)
    length_bits = ""
    for i in range(32):
        idx = indices[i]
        length_bits += str(flat[idx] & 1)

    length_bytes = bits_to_bytes(length_bits)
    message_length = struct.unpack(">I", length_bytes)[0]

    total_message_bits = message_length * 8
    message_bits = ""

    for i in range(32, 32 + total_message_bits):
        idx = indices[i]
        message_bits += str(flat[idx] & 1)

    message_bytes = bits_to_bytes(message_bits)

    return decrypt_message(message_bytes, password)

# -----------------------
# ROUTE
# -----------------------

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        image_file = request.files["image"]
        password = request.form["password"]
        method = request.form["method"]

        if image_file.filename == "":
            return "No file uploaded"

        filepath = os.path.join(UPLOAD_FOLDER, image_file.filename)
        image_file.save(filepath)

        try:
            if method == "sequential":
                message = extract_lsb_sequential(filepath, password)
            else:
                message = extract_lsb_random(filepath, password)

            return render_template("extractor.html", result=message)

        except Exception as e:
            return render_template("extractor.html",
                                   result="Extraction failed.")

    return render_template("extractor.html")

# -----------------------

if __name__ == "__main__":
    app.run(debug=True)
