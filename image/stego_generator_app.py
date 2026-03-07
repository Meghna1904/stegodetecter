import os
import numpy as np
from PIL import Image
import hashlib
import random
import struct
from flask import Flask, request, render_template, send_file

# -----------------------
# CONFIG
# -----------------------

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "outputs"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app = Flask(__name__)

# -----------------------
# ENCRYPTION
# -----------------------

def encrypt_message(message, password):
    key = hashlib.sha256(password.encode()).digest()
    encrypted = bytearray()

    for i, byte in enumerate(message.encode()):
        encrypted.append(byte ^ key[i % len(key)])

    return bytes(encrypted)

# -----------------------
# BIT CONVERSION
# -----------------------

def bytes_to_bits(byte_data):
    return ''.join(format(byte, '08b') for byte in byte_data)

def bits_to_bytes(bit_string):
    return bytes(int(bit_string[i:i+8], 2)
                 for i in range(0, len(bit_string), 8))

# -----------------------
# PAYLOAD PREPARATION
# -----------------------

def prepare_payload(message_bytes):
    length = len(message_bytes)
    header = struct.pack(">I", length)
    return header + message_bytes

# -----------------------
# SEQUENTIAL EMBEDDING
# -----------------------

def embed_lsb_sequential(input_path, output_path, message, password):

    img = Image.open(input_path).convert("RGB")
    data = np.array(img)
    flat = data.flatten()

    if password:
        message_bytes = encrypt_message(message, password)
    else:
        message_bytes = message.encode()

    payload = prepare_payload(message_bytes)
    bits = bytes_to_bits(payload)

    if len(bits) > len(flat):
        raise ValueError("Message too large for image capacity")

    for i in range(len(bits)):
        flat[i] = (flat[i] & 254) | int(bits[i])

    stego_data = flat.reshape(data.shape)
    stego_img = Image.fromarray(stego_data.astype('uint8'))
    stego_img.save(output_path)

# -----------------------
# RANDOM EMBEDDING
# -----------------------

def embed_lsb_random(input_path, output_path, message, password):

    img = Image.open(input_path).convert("RGB")
    data = np.array(img)
    flat = data.flatten()

    message_bytes = encrypt_message(message, password)
    payload = prepare_payload(message_bytes)
    bits = bytes_to_bits(payload)

    if len(bits) > len(flat):
        raise ValueError("Message too large")

    random.seed(password)
    indices = list(range(len(flat)))
    random.shuffle(indices)

    for i in range(len(bits)):
        idx = indices[i]
        flat[idx] = (flat[idx] & 254) | int(bits[i])

    stego_data = flat.reshape(data.shape)
    stego_img = Image.fromarray(stego_data.astype('uint8'))
    stego_img.save(output_path)

# -----------------------
# ROUTES
# -----------------------

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        image_file = request.files["image"]
        message = request.form["message"]
        password = request.form["password"]
        method = request.form["method"]

        if image_file.filename == "":
            return "No image uploaded"

        input_path = os.path.join(UPLOAD_FOLDER, image_file.filename)
        output_path = os.path.join(OUTPUT_FOLDER, "stego_" + image_file.filename)

        image_file.save(input_path)

        if method == "sequential":
            embed_lsb_sequential(input_path, output_path, message, password)
        else:
            embed_lsb_random(input_path, output_path, message, password)

        return send_file(output_path, as_attachment=True)

    return render_template("generator.html")

# -----------------------

if __name__ == "__main__":
    app.run(debug=True)
