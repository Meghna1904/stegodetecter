import os
import torch
import torch.nn as nn
import torch.nn.functional as F
import pandas as pd
import joblib
import subprocess
import re
from PIL import Image
from torchvision import transforms
from flask import Flask, request, render_template, send_file, jsonify
from stego_system import StegoSystem

stego_engine = StegoSystem()
# ------------------------
# CONFIG
# ------------------------
UPLOAD_FOLDER = "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB limit
HIGH_CONF = 0.80
LOW_CONF = 0.20
DELIMITER = "<<END>>"

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

device = torch.device("cpu")

# ------------------------
# STATIC MODEL ARCHITECTURE
# ------------------------

class HighPassLayer(nn.Module):
    def __init__(self):
        super().__init__()
        kernel1 = torch.tensor([[0,0,0],[0,1,-1],[0,0,0]], dtype=torch.float32)
        kernel2 = torch.tensor([[0,0,0],[0,1,0],[0,-1,0]], dtype=torch.float32)
        kernel3 = torch.tensor([[0,-1,0],[-1,4,-1],[0,-1,0]], dtype=torch.float32)

        base_kernels = torch.stack([kernel1, kernel2, kernel3])
        base_kernels = base_kernels.unsqueeze(1)
        weight = base_kernels.repeat(3,1,1,1)

        self.weight = nn.Parameter(weight, requires_grad=False)

    def forward(self, x):
        return F.conv2d(x, self.weight, padding=1, groups=3)


class ResidualBlock(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(channels)

    def forward(self, x):
        identity = x
        out = F.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += identity
        return F.relu(out)


class StegoHighClassNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.hpf = HighPassLayer()
        self.conv1 = nn.Conv2d(9, 64, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(64)
        self.res1 = ResidualBlock(64)
        self.res2 = ResidualBlock(64)
        self.res3 = ResidualBlock(64)
        self.conv2 = nn.Conv2d(64, 128, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(128)
        self.pool = nn.AdaptiveAvgPool2d((1,1))
        self.fc = nn.Linear(128, 1)

    def forward(self, x):
        x = self.hpf(x)
        x = F.relu(self.bn1(self.conv1(x)))
        x = self.res1(x)
        x = self.res2(x)
        x = self.res3(x)
        x = F.relu(self.bn2(self.conv2(x)))
        x = self.pool(x)
        x = x.view(x.size(0), -1)
        x = self.fc(x)
        return x


# ------------------------
# LOAD MODELS
# ------------------------

static_model = StegoHighClassNet()
static_model.load_state_dict(torch.load("best_model.pth", map_location=device))
static_model.eval()

dynamic_model = joblib.load("stego_model.pkl")
label_encoder = joblib.load("label_encoder.pkl")
training_feature_columns = joblib.load("feature_columns.pkl")

print("Models loaded successfully.")

# ------------------------
# STATIC PREDICT
# ------------------------

def static_predict(image_path):

    transform = transforms.Compose([
        transforms.Resize((256,256)),
        transforms.ToTensor()
    ])

    image = Image.open(image_path).convert("RGB")
    image = transform(image).unsqueeze(0)

    with torch.no_grad():
        output = static_model(image)
        prob = torch.sigmoid(output).item()

    return prob


# ------------------------
# DYNAMIC TAG EXTRACTION
# ------------------------

def extract_tags_for_prediction(img_p):

    img = Image.open(img_p).convert("RGB")
    bits = ""

    for r, g, b in img.getdata():
        bits += str(r & 1) + str(g & 1) + str(b & 1)
        if len(bits) > 6000:
            break

    text = "".join(chr(int(bits[i:i+8], 2)) for i in range(0, len(bits), 8))
    return text.split(DELIMITER)[0] if DELIMITER in text else None


# ------------------------
# HYBRID PIPELINE
# ------------------------

def hybrid_predict(image_path):

    explanation = []

    static_prob = static_predict(image_path)
    explanation.append(f"Static Probability: {static_prob:.3f}")

    # -------------------------
    # DECISION LOGIC
    # -------------------------

    if static_prob >= HIGH_CONF:
        explanation.append("High confidence STEGO via static model.")
        return "STEGO", explanation

    # Only if static says CLEAN → go to dynamic
    if static_prob <= LOW_CONF:
        explanation.append("Static indicates CLEAN → Triggering dynamic analysis.")

        tags = extract_tags_for_prediction(image_path)

        cmd = ["python", "payload_sim.py"]
        if tags:
            cmd.extend(["stego", tags])
        else:
            cmd.append("clean")

        result = subprocess.run(cmd, capture_output=True, text=True)
        simulated_log = result.stdout

        keywords = [
            "Network:",
            "File System:",
            "Registry:",
            "Process:",
            "DNS Query:",
            "Sleep calls:",
            "System:",
            "Keylogger process",
            "temporary executable",
            "Startup Key added",
            "Encrypting files"
        ]

        features = {}
        for keyword in keywords:
            col = re.sub(r'[^a-zA-Z0-9_]', '_', keyword.strip()).lower()
            features[f'feature_{col}'] = len(
                re.findall(re.escape(keyword), simulated_log)
            )

        df = pd.DataFrame([features])
        df = df[training_feature_columns]

        pred = dynamic_model.predict(df)[0]
        label = label_encoder.inverse_transform([pred])[0]

        explanation.append(f"Dynamic Verdict: {label.upper()}")

        return label.upper(), explanation

    # If static is uncertain (middle zone)
    explanation.append("Static uncertain → Returning STATIC result only.")
    
    if static_prob > 0.5:
        return "STEGO", explanation
    else:
        return "CLEAN", explanation

@app.route("/embed", methods=["GET", "POST"])
def embed():

    if request.method == "POST":

        file = request.files["image"]
        message = request.form.get("message")
        method = request.form.get("method")
        password = request.form.get("password")

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

        output_path = os.path.join(app.config["UPLOAD_FOLDER"], "stego_output.png")

        if method == "sequential":
            stego_engine.embed_sequential(filepath, output_path,
                                          message, "length", password)

        elif method == "2bit":
            stego_engine.embed_2bit(filepath, output_path,
                                    message, "length", password)

        elif method == "rchannel":
            stego_engine.embed_r_channel(filepath, output_path,
                                         message, "length", password)

        elif method == "random":
            stego_engine.embed_random(filepath, output_path,
                                      message, "length", password)

        return send_file(output_path, as_attachment=True)

    return render_template("embed.html")


@app.route("/extract", methods=["GET", "POST"])
def extract():

    extracted_message = None

    if request.method == "POST":

        file = request.files["image"]
        password = request.form.get("password")

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

        extracted_message = stego_engine.auto_extract(filepath, password)

        if request.headers.get("Accept") == "application/json":
            return jsonify({"extracted_message": extracted_message})

    return render_template("extract.html",
                           extracted_message=extracted_message)

# ------------------------
# ROUTES
# ------------------------

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        if "image" not in request.files:
            if request.headers.get("Accept") == "application/json":
                return jsonify({"error": "No file uploaded"}), 400
            return render_template("index.html", result="No file uploaded")

        file = request.files["image"]

        if file.filename == "":
            if request.headers.get("Accept") == "application/json":
                return jsonify({"error": "No file selected"}), 400
            return render_template("index.html", result="No file selected")

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

        label, explanation = hybrid_predict(filepath)

        if request.headers.get("Accept") == "application/json":
            return jsonify({"verdict": label, "details": explanation})

        return render_template(
            "index.html",
            result=label,
            details="\n".join(explanation)
        )

    return render_template("index.html")



if __name__ == "__main__":
    app.run()
