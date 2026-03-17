"""
sandbox_sim.py — Sandbox Behavioral Simulation Engine
======================================================
Simulates a safe sandbox environment that:
  1) Extracts any hidden payload from the file
  2) Inspects the raw content for malicious indicators
  3) Simulates behavioral execution to detect threats

Supported checks:
  - Script/command injection detection
  - Network indicator analysis (URLs, IPs, domains, C2 patterns)
  - DOCX-specific: macro/VBA, hidden text, custom XML payloads, external rels
  - File system operation indicators
  - Encoded payload detection (base64, hex shellcode)
  - Process/registry manipulation patterns
  - Persistence mechanism detection
"""

import re
import base64
import struct
import math
import os


# ─── Indicator pattern libraries ──────────────────────────────────────────────

SCRIPT_PATTERNS = [
    (r'\b(eval|exec|system|popen|subprocess|os\.system)\s*\(', "Code execution function call"),
    (r'\b(import\s+os|import\s+subprocess|import\s+socket)', "Dangerous module import"),
    (r'<script[\s>]', "Embedded JavaScript/HTML script tag"),
    (r'/JavaScript|/JS\b', "PDF JavaScript action"),
    (r'/OpenAction|/AA\b', "PDF auto-execution trigger"),
    (r'/Launch\b', "PDF application launch action"),
    (r'\bpowershell\b|\bcmd\.exe\b|\b/bin/sh\b|\bbash\b', "Shell/command interpreter reference"),
    (r'\bShell\s*\(|WScript\.Shell|CreateObject', "Windows scripting object"),
    (r'\bInvoke-Expression\b|\bIEX\b|\b-enc\b', "PowerShell obfuscation"),
]

NETWORK_PATTERNS = [
    (r'https?://[^\s"\'<>]+', "HTTP/HTTPS URL"),
    (r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', "IPv4 address"),
    (r'\b(connect|socket|bind|listen|recv|send)\s*\(', "Network socket operation"),
    (r'\b(wget|curl|fetch|XMLHttpRequest|requests\.get)\b', "Remote file download"),
    (r'DNS Query|dns\.resolve|nslookup|dig\s+', "DNS resolution"),
    (r'\b(reverse.?shell|bind.?shell|meterpreter|c2.?beacon)\b', "Known C2/exploit framework"),
    (r'\bport\s*=?\s*\d{4,5}\b', "Port number reference"),
]

FILE_PATTERNS = [
    (r'\b(open|fopen|CreateFile|WriteFile)\s*\(', "File open/create operation"),
    (r'\\Temp\\|/tmp/|%TEMP%|%APPDATA%', "Temporary/appdata directory access"),
    (r'\.(exe|dll|bat|cmd|ps1|vbs|scr)\b', "Executable file extension"),
    (r'\bEncrypting files|ransomware|\.locked\b', "Ransomware behavior"),
    (r'\bdropper|payload\.exe|stage[0-9]\b', "Malware dropper/stager"),
]

PERSISTENCE_PATTERNS = [
    (r'HKEY_|RegSetValue|Registry:', "Windows registry manipulation"),
    (r'\\CurrentVersion\\Run|Startup\s*Key', "Autostart/persistence mechanism"),
    (r'crontab|systemctl|launchd|\.plist\b', "Unix persistence mechanism"),
    (r'\bschtasks|at\s+\d|Task\s*Scheduler\b', "Scheduled task creation"),
]

PROCESS_PATTERNS = [
    (r'\b(CreateProcess|ShellExecute|Process\.Start|spawn)\b', "Process creation"),
    (r'\bkeylog|screen.?capture|clipboard\b', "Spyware behavior"),
    (r'\bprivilege.?escalat|sudo|runas|admin\b', "Privilege escalation"),
    (r'\binject|hook|DLL.?inject|hollowing\b', "Process injection"),
    (r'\blistener|beacon|callback|heartbeat\b', "C2 callback behavior"),
]

ENCODED_PATTERNS = [
    (r'[A-Za-z0-9+/]{40,}={1,2}', "Base64-encoded data block with padding"),
    (r'(\\x[0-9a-fA-F]{2}){8,}', "Hex-encoded shellcode"),
    (r'(%[0-9a-fA-F]{2}){8,}', "URL-encoded payload"),
    (r'0x[0-9a-fA-F]{8,}', "Hex literal payload"),
]


# ─── Payload extraction ──────────────────────────────────────────────────────

def extract_payload_pdf(filepath: str) -> tuple:
    """Extract any hidden payload from a PDF (bytes after %%EOF + inline JS/actions)."""
    with open(filepath, 'rb') as f:
        raw = f.read()

    text = raw.decode(errors='ignore')
    payloads = []

    # 1) Bytes after %%EOF (our stego marker or any appended data)
    eof_pos = raw.rfind(b'%%EOF')
    if eof_pos != -1:
        after_eof = raw[eof_pos + 5:].strip()
        if len(after_eof) > 5:
            payloads.append(("EOF_PAYLOAD", after_eof.decode(errors='ignore')))

    # 2) Embedded JavaScript blocks
    js_blocks = re.findall(r'/JavaScript\s*\((.*?)\)', text, re.S)
    js_blocks += re.findall(r'/JS\s*\((.*?)\)', text, re.S)
    for block in js_blocks:
        payloads.append(("JS_BLOCK", block))

    # 3) Embedded streams that look suspicious
    streams = re.findall(r'stream\r?\n(.*?)endstream', text, re.S)
    for s in streams:
        if len(s) > 50:
            # Check for high entropy (encrypted/compressed data)
            entropy = _calc_entropy(s.encode(errors='ignore'))
            if entropy > 7.5:
                payloads.append(("HIGH_ENTROPY_STREAM", s[:500]))

    return text, payloads


def extract_payload_audio(filepath: str) -> tuple:
    """Extract any hidden payload from an audio file (LSB extraction attempt)."""
    import wave
    payload_text = ""
    try:
        with wave.open(filepath, 'rb') as w:
            n_frames = w.getnframes()
            frames = w.readframes(min(n_frames, 44100 * 5))  # up to 5 seconds

        samples = []
        for i in range(0, len(frames), 2):
            if i + 1 < len(frames):
                samples.append(struct.unpack('<h', frames[i:i+2])[0])

        # Extract LSB bits
        bits = [str(s & 1) for s in samples[:8000]]
        chars = []
        for i in range(0, len(bits) - 7, 8):
            byte_val = int(''.join(bits[i:i+8]), 2)
            if byte_val == 0:
                break
            if 32 <= byte_val < 127 or byte_val in (10, 13, 9):
                chars.append(chr(byte_val))
            else:
                # Non-printable chars → likely no message or end of message
                if len(chars) > 5:
                    break
                chars = []

        payload_text = ''.join(chars)
    except Exception:
        pass

    return payload_text, [("LSB_PAYLOAD", payload_text)] if len(payload_text) > 3 else []


def extract_payload_docx(filepath: str) -> tuple:
    """
    Extract suspicious payloads from a DOCX file (which is a ZIP archive).
    Looks for: stego comment markers, VBA/macro content, custom XML parts,
    embedded objects, base64 attribute blobs, and external relationship targets.
    """
    import zipfile, re
    text = ""
    payloads = []

    _STEGO_MARKER = b"<!--STEGO:"
    _STEGO_END    = b":STEGO-->"

    try:
        with zipfile.ZipFile(filepath, 'r') as zf:
            names = zf.namelist()

            # 1) Stego comment payload (our own embed method)
            try:
                doc_xml = zf.read('word/document.xml')
                text += doc_xml.decode(errors='ignore')
                start = doc_xml.find(_STEGO_MARKER)
                end   = doc_xml.find(_STEGO_END)
                if start != -1 and end != -1:
                    hex_payload = doc_xml[start + len(_STEGO_MARKER):end].decode(errors='ignore')
                    payloads.append(("DOCX_STEGO_COMMENT", hex_payload))
            except Exception:
                pass

            # 2) VBA / macro binary
            for name in names:
                if 'vbaProject' in name or name.endswith('.bin'):
                    try:
                        vba_data = zf.read(name).decode(errors='ignore')
                        payloads.append(("VBA_MACRO", vba_data[:1000]))
                        text += vba_data
                    except Exception:
                        pass

            # 3) Custom XML parts
            for name in names:
                if name.startswith('customXml/'):
                    try:
                        cx = zf.read(name).decode(errors='ignore')
                        payloads.append(("CUSTOM_XML", cx[:500]))
                        text += cx
                    except Exception:
                        pass

            # 4) Embedded objects
            for name in names:
                if '/embeddings/' in name:
                    try:
                        e_data = zf.read(name).decode(errors='ignore')
                        payloads.append(("EMBEDDED_OBJECT", e_data[:500]))
                        text += e_data
                    except Exception:
                        pass

            # 5) All other XML parts (for pattern scanning)
            for name in names:
                if (name.endswith('.xml') or name.endswith('.rels')) and name != 'word/document.xml':
                    try:
                        text += zf.read(name).decode(errors='ignore')
                    except Exception:
                        pass

            # 6) Long base64 attributes (embedded payload)
            b64_attrs = re.findall(r'"([A-Za-z0-9+/]{40,}={0,2})"', text)
            for b64 in b64_attrs[:3]:
                payloads.append(("BASE64_ATTR", b64))

    except zipfile.BadZipFile:
        payloads.append(("CORRUPT_ZIP", "File is not a valid ZIP/DOCX archive — possibly obfuscated"))
        text = ""
    except Exception as exc:
        text = str(exc)

    return text, payloads


def _calc_entropy(data: bytes) -> float:
    """Shannon entropy of a byte string."""
    if not data:
        return 0.0
    freq = {}
    for b in data:
        freq[b] = freq.get(b, 0) + 1
    entropy = 0.0
    for cnt in freq.values():
        p = cnt / len(data)
        entropy -= p * math.log2(p)
    return entropy


# ─── Sandbox behavioral analysis ─────────────────────────────────────────────

def _scan_patterns(text: str, patterns: list, category: str) -> list:
    """Scan text against a pattern library. Returns list of (category, description, match)."""
    findings = []
    for pattern, desc in patterns:
        matches = re.findall(pattern, text, re.I)
        if matches:
            # Deduplicate and limit
            unique = list(set(m if isinstance(m, str) else m[0] for m in matches))[:3]
            findings.append({
                "category": category,
                "description": desc,
                "matches": unique,
                "count": len(matches),
            })
    return findings


def sandbox_analyze(text: str, payloads: list) -> dict:
    """
    Run the full sandbox behavioral simulation on extracted content.
    Returns a structured analysis result.
    """
    all_text = text
    for ptype, pdata in payloads:
        all_text += "\n" + str(pdata)

    # Try to decode any base64 content for deeper inspection
    b64_matches = re.findall(r'[A-Za-z0-9+/]{40,}={0,2}', all_text)
    for b64 in b64_matches[:5]:
        try:
            decoded = base64.b64decode(b64).decode(errors='ignore')
            all_text += "\n" + decoded
        except Exception:
            pass

    # Run all pattern scans
    script_hits     = _scan_patterns(all_text, SCRIPT_PATTERNS, "🔧 Script/Code Execution")
    network_hits    = _scan_patterns(all_text, NETWORK_PATTERNS, "🌐 Network Activity")
    file_hits       = _scan_patterns(all_text, FILE_PATTERNS, "📁 File System Operations")
    persistence_hits = _scan_patterns(all_text, PERSISTENCE_PATTERNS, "🔒 Persistence Mechanisms")
    process_hits    = _scan_patterns(all_text, PROCESS_PATTERNS, "⚙️ Process Manipulation")
    encoded_hits    = _scan_patterns(all_text, ENCODED_PATTERNS, "🔐 Encoded/Obfuscated Content")

    all_hits = script_hits + network_hits + file_hits + persistence_hits + process_hits + encoded_hits

    # Calculate threat score (cap count at 2 per category to prevent runaway scores from normal file text)
    weights = {
        "🔧 Script/Code Execution": 3.0,
        "🌐 Network Activity": 2.5,
        "📁 File System Operations": 2.0,
        "🔒 Persistence Mechanisms": 3.0,
        "⚙️ Process Manipulation": 2.5,
        "🔐 Encoded/Obfuscated Content": 1.5,
    }
    threat_score = sum(weights.get(h["category"], 1) * min(h["count"], 2) for h in all_hits)

    # Payload presence itself is a strong indicator
    payload_weights = {
        "EOF_PAYLOAD": 4.0,         # data appended after %%EOF — classic stego
        "JS_BLOCK": 4.5,            # embedded JavaScript — active threat
        "HIGH_ENTROPY_STREAM": 2.0, # encrypted/compressed hidden data
        "LSB_PAYLOAD": 4.0,         # extracted hidden message from audio LSB
    }
    for ptype, pdata in payloads:
        threat_score += payload_weights.get(ptype, 3.0)

    # Determine dynamic verdict (Raise threshold to 4.0 to prevent false positives on clean files)
    if threat_score >= 4.0:
        dynamic_verdict = "STEGO"
    else:
        dynamic_verdict = "CLEAN"

    return {
        "verdict": dynamic_verdict,
        "threat_score": round(threat_score, 1),
        "payload_count": len(payloads),
        "findings": all_hits,
        "payloads_summary": [(p[0], len(str(p[1]))) for p in payloads],
    }


# ─── High-level API ──────────────────────────────────────────────────────────

def dynamic_analyze_pdf(filepath: str) -> tuple:
    """Full sandbox dynamic analysis for a PDF file."""
    text, payloads = extract_payload_pdf(filepath)
    result = sandbox_analyze(text, payloads)

    # Build human-readable reason
    reasons = []
    if result["payload_count"] > 0:
        for ptype, psize in result["payloads_summary"]:
            reasons.append(f"Extracted {ptype}: {psize} bytes")

    for finding in result["findings"]:
        reasons.append(
            f"{finding['category']}: {finding['description']} "
            f"(×{finding['count']}, e.g. {finding['matches'][0][:50]})"
        )

    if not reasons:
        reason_text = "No hidden payload after %%EOF. No JavaScript, OpenAction, Launch, or embedded files. No encoded payloads or network indicators."
    else:
        reason_text = "; ".join(reasons) + f". [Threat Score: {result['threat_score']}]"

    return result["verdict"], reason_text, result


def dynamic_analyze_audio(filepath: str) -> tuple:
    """Full sandbox dynamic analysis for an audio file."""
    payload_text, payloads = extract_payload_audio(filepath)

    # Also get LSB statistics
    lsb_stats = _get_lsb_stats(filepath)

    result = sandbox_analyze(payload_text, payloads)

    # Merge LSB stats into findings
    if lsb_stats:
        result["lsb_stats"] = lsb_stats

    # Build human-readable reason
    reasons = []
    if result["payload_count"] > 0:
        for ptype, psize in result["payloads_summary"]:
            reasons.append(f"Extracted {ptype}: {psize} chars of hidden data")

    for finding in result["findings"]:
        reasons.append(
            f"{finding['category']}: {finding['description']} "
            f"(×{finding['count']})"
        )

    if lsb_stats and lsb_stats.get("anomaly"):
        reasons.append(
            f"LSB anomaly: bit_ratio={lsb_stats['bit_ratio']:.3f}, "
            f"transition_rate={lsb_stats['transition_rate']:.3f}"
        )
        if result["verdict"] == "CLEAN":
            result["verdict"] = "STEGO"  # LSB anomaly alone is suspicious

    if not reasons:
        reason_text = "No LSB-encoded payload extracted. LSB statistics normal. No script, network, or file operation indicators."
    else:
        reason_text = "; ".join(reasons) + f". [Threat Score: {result['threat_score']}]"

    return result["verdict"], reason_text, result


def dynamic_analyze_docx(filepath: str) -> tuple:
    """
    Full dynamic analysis for a DOCX file.
    Primary: uses dynamic_docx_model.pkl via docx_stego.predict_docx_dynamic
             (features: macro_presence, external_links, suspicious_keywords).
    Fallback: generic sandbox payload analysis if model unavailable.
    """
    # ── Primary: trained dynamic model ───────────────────────────────────
    try:
        from docx_stego import predict_docx_dynamic
        verdict, reason_text, dyn_feats = predict_docx_dynamic(filepath)

        # Also run payload extraction to enrich findings
        text, payloads = extract_payload_docx(filepath)
        payload_notes = []
        for ptype, pdata in payloads:
            payload_notes.append(f"Extracted {ptype}: {len(str(pdata))} bytes")

        if payload_notes:
            reason_text = "; ".join(payload_notes) + "; " + reason_text
            # If our own stego marker exists, force STEGO regardless of model
            if any(p[0] == "DOCX_STEGO_COMMENT" for p in payloads):
                verdict = "STEGO"

        result = {
            "verdict": verdict,
            "threat_score": None,
            "payload_count": len(payloads),
            "findings": [],
            "dynamic_features": dyn_feats,
        }
        return verdict, reason_text, result

    except Exception as exc:
        pass  # fall through to sandbox fallback

    # ── Fallback: generic content sandbox ─────────────────────────────────
    text, payloads = extract_payload_docx(filepath)
    result = sandbox_analyze(text, payloads)

    _DOCX_WEIGHTS = {
        "DOCX_STEGO_COMMENT": 5.0,
        "VBA_MACRO":          4.5,
        "CUSTOM_XML":         2.0,
        "EMBEDDED_OBJECT":    3.0,
        "BASE64_ATTR":        2.5,
        "CORRUPT_ZIP":        3.0,
    }
    extra_score = sum(_DOCX_WEIGHTS.get(p[0], 1.5) for p in payloads)
    result["threat_score"] = round(result["threat_score"] + extra_score, 1)
    if result["threat_score"] >= 4.0:
        result["verdict"] = "STEGO"

    reasons = [f"Extracted {ptype}: {len(str(pdata))} bytes" for ptype, pdata in payloads]
    for finding in result["findings"]:
        reasons.append(
            f"{finding['category']}: {finding['description']} "
            f"(\u00d7{finding['count']}, e.g. {finding['matches'][0][:50]})"
        )

    if not reasons:
        reason_text = (
            "No stego comment markers, VBA macros, custom XML payloads, or external OLE objects found. "
            "No script, network, or persistence indicators detected."
        )
    else:
        reason_text = "; ".join(reasons) + f". [Threat Score: {result['threat_score']}]"

    return result["verdict"], reason_text, result




def _get_lsb_stats(filepath: str) -> dict:
    """Get LSB statistical properties of audio samples."""
    try:
        import wave
        import numpy as np
        with wave.open(filepath, 'rb') as w:
            n_frames = w.getnframes()
            frames = w.readframes(min(n_frames, 44100))
        samples = np.frombuffer(frames, dtype=np.int16)
        if len(samples) < 100:
            return {}
        lsb_bits = samples[:1000] & 1
        bit_ratio = float(np.mean(lsb_bits))
        transitions = float(np.sum(np.abs(np.diff(lsb_bits))))
        transition_rate = transitions / len(lsb_bits) if len(lsb_bits) > 1 else 0.5
        anomaly = abs(bit_ratio - 0.5) > 0.15 or transition_rate < 0.3
        return {
            "bit_ratio": bit_ratio,
            "transition_rate": transition_rate,
            "anomaly": anomaly,
        }
    except Exception:
        return {}


# ─── CLI test ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python sandbox_sim.py <pdf|audio|docx> <filepath>")
        sys.exit(1)

    ftype = sys.argv[1]
    fpath = sys.argv[2]

    if ftype == "pdf":
        verdict, reason, result = dynamic_analyze_pdf(fpath)
    elif ftype == "audio":
        verdict, reason, result = dynamic_analyze_audio(fpath)
    elif ftype == "docx":
        verdict, reason, result = dynamic_analyze_docx(fpath)
    else:
        print(f"Unknown type: {ftype}")
        sys.exit(1)

    print(f"Dynamic Verdict: {verdict}")
    print(f"Threat Score: {result['threat_score']}")
    print(f"Payloads Found: {result['payload_count']}")
    print(f"Reason: {reason}")
    for f in result["findings"]:
        print(f"  {f['category']}: {f['description']} (×{f['count']})")
