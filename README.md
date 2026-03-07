# StegoGuard Shield

StegoGuard Shield is a comprehensive Steganography Detection and Manipulation platform. It intercepts potential threats hidden in media files (images, audio, and PDFs) by analyzing them using a cutting-edge 2-stage analysis pipeline and provides an interface to embed and extract hidden steganographic data.

## Features

### 1. Two-Stage Threat Analysis
StegoGuard analyzes files through two advanced stages to ensure comprehensive threat detection:
- **Stage 1: Static Analysis**: Uses Machine Learning models (CNNs for images, Random Forest on MFCCs for audio, and Ensembles for PDFs) to detect structural anomalies, hidden data markers, and confidence scores.
- **Stage 2: Dynamic Analysis**: Payload execution simulation and sandbox behavioral analysis. It looks for runtime indicators (network activity, registry changes, process sleep calls) to determine if a structural anomaly poses an active malicious threat.
- **Combined Verdict**: Categorizes files as `CLEAN`, `SUSPICIOUS`, or `STEGO`.

### 2. File Capabilities
- **Images**: Analyzes and embeds data using Sequential, 2-Bit LSB, R-Channel, or Random LSB steganography algorithms.
- **Audio**: Supports MFCC feature extraction and LSB analysis for WAV files.
- **PDF**: Inspects structural features and EOF payloads. 

### 3. XAI (Explainable AI) Summaries
Provides visual intelligence for static analysis results:
- **Grad-CAM** for Images.
- **LIME** for Audio features.
- **SHAP** for PDF structural features.

### 4. Chrome Extension
Includes a real-time Chrome Extension ("StegoGuard Shield") that:
- Automatically intercepts file downloads.
- Interfaces directly with the backend API to scan the files.
- Safely blocks and deletes detected malicious Steganographic payloads from the local file system.
- Alerts the user through desktop notifications and visually on-screen via injected modals.

---

## System Architecture

The project consists of three independent components working seamlessly together:

1. **Python Flask Backend (`/stego_web/app_combined.py`)**
   - Implements the API routes for image, audio, and pdf analysis.
   - Hosts the PyTorch (CNN), Scikit-Learn (RF, SVM), XGBoost models, and Sandbox simulators.
   - Provides endpoints for XAI metrics, file embedding, and file extraction.

2. **React Frontend (`/frontend`)**
   - Fast, interactive UI for manual file uploading and dashboard analytics.
   - Allows users to upload files and view 2-stage predictions or XAI charts.

3. **Chrome Extension (`/chrome_extension`)**
   - Manifest v3 based service worker that listens to `chrome.downloads`.
   - Sends downloaded file paths to the local Flask server (`/api/scan_local`) for background verification.

---

## Installation & Setup

### Requirements
- Python 3.10+
- Node.js (v18+) for React Frontend

### 1. Python Backend setup

Navigate to the root directory and install requirements:
```bash
cd stego_web
pip install -r requirements.txt
```

*(Optional) Ensure all ML models (`best_model.pth`, `stego_model.pkl`) are present in their corresponding subdirectories (`/image`, `/audio`, `/pdf`).*

Run the Flask server:
```bash
python app_combined.py
```
The backend API will run on `http://127.0.0.1:5000`

### 2. React Frontend setup

In a new terminal, navigate to the frontend directory:
```bash
cd frontend
npm install
npm run dev
```

### 3. Chrome Extension setup

1. Open Google Chrome and go to `chrome://extensions/`.
2. Enable **Developer mode** at the top right.
3. Click **Load unpacked** and select the `chrome_extension` folder located in `stego_web/`.
4. The extension will now automatically monitor incoming downloads and route them to your local Flask server for analysis.

## Usage
- Open the React frontend (usually `localhost:5173`) to manually upload a file for analysis, or to embed your own secret payloads into images/audio/PDFs.
- To use the shield, make sure the Python backend is running, then simply download any image, audio, or PDF file inside Chrome. The extension will automatically analyze it and alert you if the file is malicious or contains hidden steganographic data.
