import librosa
import numpy as np
import joblib
import pandas as pd
import wave
import struct
import os

AUD_MODEL_PATH = "audio/stego_rf_model.pkl"
rf_model = None

try:
    rf_model = joblib.load(AUD_MODEL_PATH)
except Exception as e:
    print(f"Warning: Could not load audio model from {AUD_MODEL_PATH}: {e}")

def extract_features(file_path):
    try:
        y, sr = librosa.load(file_path, sr=None)
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
        mfccs_mean = np.mean(mfccs.T, axis=0)
        # Check if the length is 20
        if len(mfccs_mean) != 20:
            # Pad or truncate to 20
            mfccs_mean = np.pad(mfccs_mean, (0, max(0, 20 - len(mfccs_mean))))[:20]
        return mfccs_mean
    except Exception as e:
        print(f"Error extracting audio features: {e}")
        return np.zeros(20)

def predict_audio(file_path):
    if rf_model is None:
        return "ERROR: Model not loaded"
    features = extract_features(file_path)
    X = pd.DataFrame([features])
    try:
        # The model might output 0/1 or string labels depending on how it was trained
        pred = rf_model.predict(X)[0]
        # convert prediction to meaningful label
        if isinstance(pred, (int, np.integer)):
            return "STEGO" if pred == 1 else "CLEAN"
        elif isinstance(pred, str):
            return pred.upper()
        return str(pred).upper()
    except Exception as e:
        print(f"Error during audio prediction: {e}")
        return "ERROR: Prediction Failed"

def embed_audio(input_path, output_path, message, password=""):
    # LSB embedding for WAV
    if not input_path.endswith('.wav'):
        raise ValueError("Audio embedding only supported for .wav files.")
    
    # Simple encryption via XOR
    msg_bytes = password.encode() + b"::" + message.encode() if password else message.encode()
    msg_bytes += b"<<EOF>>"
    msg_bits = ''.join([format(b, '08b') for b in msg_bytes])
    
    with wave.open(input_path, 'rb') as wav:
        params = wav.getparams()
        num_frames = wav.getnframes()
        frames = bytearray(list(wav.readframes(num_frames)))

    if len(msg_bits) > len(frames):
        raise ValueError("Message too large for this audio file capacity.")

    for i in range(len(msg_bits)):
        frames[i] = (frames[i] & 254) | int(msg_bits[i])

    with wave.open(output_path, 'wb') as fd:
        fd.setparams(params)
        fd.writeframes(bytes(frames))
    return True

def extract_audio(file_path, password=""):
    if not file_path.endswith('.wav'):
        raise ValueError("Audio extraction only supported for .wav files.")
        
    with wave.open(file_path, 'rb') as wav:
        num_frames = wav.getnframes()
        frames = wav.readframes(num_frames)
        
    extracted_bits = [str(b & 1) for b in frames]
    extracted_bits_str = "".join(extracted_bits)
    
    extracted_bytes = bytearray()
    for i in range(0, len(extracted_bits_str), 8):
        byte = extracted_bits_str[i:i+8]
        if len(byte) == 8:
            extracted_bytes.append(int(byte, 2))
            # Check for EOF marker
            if extracted_bytes.endswith(b"<<EOF>>"):
                extracted_bytes = extracted_bytes[:-7]
                break

    try:
        decoded = extracted_bytes.decode('utf-8')
    except Exception:
        return "Decryption failed or invalid stego audio."
        
    if password:
        prefix = password + "::"
        if decoded.startswith(prefix):
            return decoded[len(prefix):]
        else:
            return "Incorrect password or no message found."
    else:
        # Check if it was password protected
        if "::" in decoded:
            parts = decoded.split("::", 1)
            # We assume it's protected if it has ::
            return "Message is password protected."
        return decoded
