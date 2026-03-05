import numpy as np
from PIL import Image
import hashlib
import random
import struct
import argparse
import string
import sys

DELIMITER = b"<<END>>"

# =====================================================
# ================= UTILITY ============================
# =====================================================

def encrypt_message(message, password):
    key = hashlib.sha256(password.encode()).digest()
    encrypted = bytearray()
    for i, byte in enumerate(message.encode()):
        encrypted.append(byte ^ key[i % len(key)])
    return bytes(encrypted)


def decrypt_message(data, password):
    key = hashlib.sha256(password.encode()).digest()
    decrypted = bytearray()
    for i, byte in enumerate(data):
        decrypted.append(byte ^ key[i % len(key)])
    return decrypted.decode(errors="ignore")


def bytes_to_bits(data):
    return ''.join(format(byte, '08b') for byte in data)


def bits_to_bytes(bits):
    return bytes(int(bits[i:i+8], 2)
                 for i in range(0, len(bits), 8))


def readable_score(text):
    if not text:
        return 0
    printable = sum(c in string.printable for c in text)
    return printable / len(text)


# =====================================================
# ================= CORE ENGINE ========================
# =====================================================

class StegoSystem:

    # -------------------------------------------------
    # Capacity
    # -------------------------------------------------
    def calculate_capacity(self, image_path):
        img = Image.open(image_path)
        w, h = img.size
        channels = len(img.getbands())
        total_bits = w * h * channels
        return total_bits // 8

    # -------------------------------------------------
    # Payload
    # -------------------------------------------------
    def build_payload(self, message, mode="length", password=""):

        if password:
            data = encrypt_message(message, password)
        else:
            data = message.encode()

        if mode == "length":
            length = struct.pack(">I", len(data))
            return length + data

        elif mode == "delimiter":
            return data + DELIMITER

        else:
            raise ValueError("Invalid payload mode")

    # =================================================
    # =============== EMBEDDING =======================
    # =================================================

    def embed_sequential(self, input_path, output_path,
                         message, payload_mode, password):

        img = Image.open(input_path).convert("RGB")
        data = np.array(img)
        flat = data.flatten()

        payload = self.build_payload(message,
                                     payload_mode,
                                     password)
        bits = bytes_to_bits(payload)

        if len(bits) > len(flat):
            raise ValueError("Message too large")

        for i in range(len(bits)):
            flat[i] = (flat[i] & 254) | int(bits[i])

        stego = flat.reshape(data.shape)
        Image.fromarray(stego.astype("uint8")).save(output_path)


    def embed_2bit(self, input_path, output_path,
                   message, payload_mode, password):

        img = Image.open(input_path).convert("RGB")
        data = np.array(img)
        flat = data.flatten()

        payload = self.build_payload(message,
                                     payload_mode,
                                     password)
        bits = bytes_to_bits(payload)

        if len(bits) > len(flat) * 2:
            raise ValueError("Message too large")

        for i in range(0, len(bits), 2):
            idx = i // 2
            two_bits = bits[i:i+2].ljust(2, '0')
            flat[idx] = (flat[idx] & 252) | int(two_bits, 2)

        stego = flat.reshape(data.shape)
        Image.fromarray(stego.astype("uint8")).save(output_path)


    def embed_r_channel(self, input_path, output_path,
                        message, payload_mode, password):

        img = Image.open(input_path).convert("RGB")
        data = np.array(img)
        r = data[:, :, 0].flatten()

        payload = self.build_payload(message,
                                     payload_mode,
                                     password)
        bits = bytes_to_bits(payload)

        if len(bits) > len(r):
            raise ValueError("Message too large")

        for i in range(len(bits)):
            r[i] = (r[i] & 254) | int(bits[i])

        data[:, :, 0] = r.reshape(data[:, :, 0].shape)
        Image.fromarray(data.astype("uint8")).save(output_path)


    def embed_random(self, input_path, output_path,
                     message, payload_mode, password):

        if not password:
            raise ValueError("Password required for random embedding")

        img = Image.open(input_path).convert("RGB")
        data = np.array(img)
        flat = data.flatten()

        payload = self.build_payload(message,
                                     payload_mode,
                                     password)
        bits = bytes_to_bits(payload)

        if len(bits) > len(flat):
            raise ValueError("Message too large")

        random.seed(password)
        indices = list(range(len(flat)))
        random.shuffle(indices)

        for i in range(len(bits)):
            flat[indices[i]] = (flat[indices[i]] & 254) | int(bits[i])

        stego = flat.reshape(data.shape)
        Image.fromarray(stego.astype("uint8")).save(output_path)


    # =================================================
    # =============== EXTRACTION ======================
    # =================================================

    def auto_extract(self, image_path, password=""):

        img = Image.open(image_path).convert("RGB")
        data = np.array(img)
        flat = data.flatten()

        candidates = []

        # ---------- Sequential Length ----------
        try:
            bits = ''.join(str(flat[i] & 1)
                           for i in range(len(flat)))
            length = struct.unpack(">I",
                     bits_to_bytes(bits[:32]))[0]
            payload_bits = bits[32:32+length*8]
            message = bits_to_bytes(payload_bits)
            text = message.decode(errors="ignore")
            candidates.append(text)
        except:
            pass

        # ---------- Delimiter ----------
        try:
            all_bytes = bits_to_bytes(bits)
            idx = all_bytes.find(DELIMITER)
            if idx != -1:
                text = all_bytes[:idx].decode(errors="ignore")
                candidates.append(text)
        except:
            pass

        # ---------- 2-bit ----------
        try:
            bits2 = ''
            for value in flat:
                bits2 += format(value & 3, '02b')
            length = struct.unpack(">I",
                     bits_to_bytes(bits2[:32]))[0]
            payload_bits = bits2[32:32+length*8]
            message = bits_to_bytes(payload_bits)
            text = message.decode(errors="ignore")
            candidates.append(text)
        except:
            pass

        # ---------- R channel ----------
        try:
            r = data[:, :, 0].flatten()
            bits_r = ''.join(str(r[i] & 1)
                             for i in range(len(r)))
            length = struct.unpack(">I",
                     bits_to_bytes(bits_r[:32]))[0]
            payload_bits = bits_r[32:32+length*8]
            message = bits_to_bytes(payload_bits)
            text = message.decode(errors="ignore")
            candidates.append(text)
        except:
            pass

        # ---------- Random ----------
        if password:
            try:
                random.seed(password)
                indices = list(range(len(flat)))
                random.shuffle(indices)
                bits_rand = ''.join(str(flat[indices[i]] & 1)
                                    for i in range(len(indices)))
                length = struct.unpack(">I",
                         bits_to_bytes(bits_rand[:32]))[0]
                payload_bits = bits_rand[32:32+length*8]
                message = bits_to_bytes(payload_bits)
                text = decrypt_message(message, password)
                candidates.append(text)
            except:
                pass

        if not candidates:
            return "No structured LSB payload detected."

        best = max(candidates, key=lambda t: readable_score(t))
        return best


# =====================================================
# ===================== MAIN ==========================
# =====================================================

def main():

    parser = argparse.ArgumentParser(
        description="Professional Stego System")

    parser.add_argument("--mode",
                        choices=["embed", "extract"],
                        required=True)

    parser.add_argument("--method",
                        choices=["sequential",
                                 "2bit",
                                 "rchannel",
                                 "random"],
                        default="sequential")

    parser.add_argument("--input", required=True)
    parser.add_argument("--output")
    parser.add_argument("--message")
    parser.add_argument("--password", default="")
    parser.add_argument("--payload",
                        choices=["length", "delimiter"],
                        default="length")

    args = parser.parse_args()

    engine = StegoSystem()

    if args.mode == "embed":

        if not args.message:
            print("Message required.")
            sys.exit()

        if not args.output:
            print("Output path required.")
            sys.exit()

        if args.method == "sequential":
            engine.embed_sequential(args.input,
                                    args.output,
                                    args.message,
                                    args.payload,
                                    args.password)

        elif args.method == "2bit":
            engine.embed_2bit(args.input,
                              args.output,
                              args.message,
                              args.payload,
                              args.password)

        elif args.method == "rchannel":
            engine.embed_r_channel(args.input,
                                   args.output,
                                   args.message,
                                   args.payload,
                                   args.password)

        elif args.method == "random":
            engine.embed_random(args.input,
                                args.output,
                                args.message,
                                args.payload,
                                args.password)

        print("Embedding completed successfully.")

    elif args.mode == "extract":

        message = engine.auto_extract(args.input,
                                      args.password)

        print("\nRecovered Message:")
        print(message)


if __name__ == "__main__":
    main()
