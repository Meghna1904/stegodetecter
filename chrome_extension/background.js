const API_URL = "http://127.0.0.1:5000/api/predict";

// Keep track of downloads we are currently scanning to prevent infinite loops
const scanningDownloads = new Set();
let isExtensionEnabled = true;

// Load initial state
chrome.storage.local.get(["stegoGuardEnabled"], (res) => {
    if (res.stegoGuardEnabled !== undefined) {
        isExtensionEnabled = res.stegoGuardEnabled;
    }
});

// Listen for state changes from popup
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && changes.stegoGuardEnabled) {
        isExtensionEnabled = changes.stegoGuardEnabled.newValue;
    }
});

function getFileType(filename) {
    const ext = filename.toLowerCase().split('.').pop();
    if (['png', 'jpg', 'jpeg'].includes(ext)) return 'image';
    if (['wav', 'mp3'].includes(ext)) return 'audio';
    if (['pdf'].includes(ext)) return 'pdf';
    if (['docx', 'doc'].includes(ext)) return 'docx';   // ← NEW
    return null;
}

// ─── Download listener ───────────────────────────────────────────────────────
chrome.downloads.onChanged.addListener((delta) => {
    if (!isExtensionEnabled) return;

    if (delta.state && delta.state.current === "complete") {
        chrome.downloads.search({ id: delta.id }, async (results) => {
            if (!results || results.length === 0) return;
            const downloadItem = results[0];
            const absolutePath = downloadItem.filename;
            if (!absolutePath) return;

            const fileType = getFileType(absolutePath);
            if (!fileType) return;

            console.log(`[StegoGuard] Download complete. Scanning: ${absolutePath}`);

            try {
                const apiRes = await fetch("http://127.0.0.1:5000/api/scan_local", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: absolutePath, type: fileType })
                });

                if (!apiRes.ok) {
                    console.warn("[StegoGuard] API error:", await apiRes.text());
                    return;
                }

                const result = await apiRes.json();
                const verdict = result.verdict ? result.verdict.toUpperCase() : "CLEAN";
                const filename = absolutePath.split(/[\\\/]/).pop();

                if (verdict === "STEGO" || verdict === "MALICIOUS" || verdict === "SUSPICIOUS") {
                    console.warn(`[StegoGuard] THREAT DETECTED: ${filename} → ${verdict}`);

                    // Show the confirmation modal — user decides Keep or Delete
                    showConfirmModal(filename, verdict, absolutePath, delta.id);
                    logBlockedFile(filename, verdict, fileType);
                } else {
                    console.log(`[StegoGuard] CLEAN: ${absolutePath}`);
                }

            } catch (err) {
                console.error("[StegoGuard] Scan failed:", err);
            }
        });
    }
});

// ─── Confirmation modal (Keep / Delete) ──────────────────────────────────────
function showConfirmModal(filename, verdict, absolutePath, downloadId) {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (!tabs || tabs.length === 0) return;

        chrome.scripting.executeScript({
            target: { tabId: tabs[0].id },
            func: (fname, vdict, fpath, dlId) => {
                // Remove any existing modal
                const existing = document.getElementById("stego-guard-alert-modal");
                if (existing) existing.remove();

                const isSusp = vdict === "SUSPICIOUS";
                const color  = isSusp ? "#ffbd2e" : "#ff3366";
                const glow   = isSusp ? "rgba(255,189,46,0.35)" : "rgba(255,51,102,0.35)";
                const icon   = isSusp ? "⚠️" : "🚨";
                const label  = isSusp ? "SUSPICIOUS" : "STEGOMALWARE DETECTED";

                const overlay = document.createElement("div");
                overlay.id = "stego-guard-alert-modal";
                Object.assign(overlay.style, {
                    position: "fixed", top: "0", left: "0",
                    width: "100vw", height: "100vh",
                    backgroundColor: "rgba(0,0,0,0.88)",
                    zIndex: "2147483647",
                    display: "flex", alignItems: "center", justifyContent: "center",
                    backdropFilter: "blur(6px)",
                    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif"
                });

                overlay.innerHTML = `
                    <div style="
                        background: #0d1117;
                        border: 1px solid ${color};
                        border-radius: 20px;
                        padding: 36px 32px;
                        max-width: 440px;
                        width: 90%;
                        text-align: center;
                        box-shadow: 0 0 60px ${glow};
                        animation: sgPop 0.3s cubic-bezier(0.34,1.56,0.64,1);
                    ">
                        <style>
                            @keyframes sgPop {
                                from { transform: scale(0.85); opacity: 0; }
                                to   { transform: scale(1);    opacity: 1; }
                            }
                            #sg-keep-btn:hover  { opacity: 0.8; }
                            #sg-delete-btn:hover { opacity: 0.8; }
                        </style>

                        <div style="font-size: 52px; margin-bottom: 12px;">${icon}</div>

                        <h2 style="
                            color: #fff; margin: 0 0 6px 0;
                            font-size: 22px; font-weight: 800; letter-spacing: -0.3px;
                        ">Threat Detected!</h2>

                        <div style="
                            color: ${color}; font-weight: 800; font-size: 12px;
                            text-transform: uppercase; letter-spacing: 1.5px;
                            margin-bottom: 18px;
                            padding: 5px 14px;
                            background: ${color}18;
                            border: 1px solid ${color}50;
                            border-radius: 20px;
                            display: inline-block;
                        ">${label}</div>

                        <p style="color: #c9d1d9; font-size: 14px; line-height: 1.6; margin-bottom: 18px;">
                            StegoGuard found a hidden payload in the file below.
                            <br>Do you want to <b style="color:#ff3366;">delete it</b> or keep it anyway?
                        </p>

                        <div style="
                            background: rgba(255,255,255,0.04);
                            padding: 10px 14px; border-radius: 10px;
                            font-family: monospace; font-size: 13px;
                            color: #8b949e; word-break: break-all;
                            border: 1px solid rgba(255,255,255,0.08);
                            margin-bottom: 26px; text-align: left;
                        ">
                            📄 ${fname}
                        </div>

                        <div style="display: flex; gap: 12px;">
                            <button id="sg-delete-btn" style="
                                flex: 1;
                                background: #ff3366;
                                color: #fff; border: none;
                                padding: 13px 0; border-radius: 10px;
                                font-weight: 800; font-size: 14px;
                                cursor: pointer; transition: opacity 0.2s;
                            ">🗑️ Delete File</button>

                            <button id="sg-keep-btn" style="
                                flex: 1;
                                background: rgba(255,255,255,0.07);
                                color: #c9d1d9;
                                border: 1px solid rgba(255,255,255,0.15);
                                padding: 13px 0; border-radius: 10px;
                                font-weight: 700; font-size: 14px;
                                cursor: pointer; transition: opacity 0.2s;
                            ">⚠️ Keep Anyway</button>
                        </div>

                        <p style="margin-top: 14px; font-size: 11px; color: #484f58;">
                            Keeping this file may put your system at risk.
                        </p>
                    </div>
                `;

                document.body.appendChild(overlay);

                // Delete → ask backend to delete the file, then dismiss
                document.getElementById("sg-delete-btn").onclick = () => {
                    fetch("http://127.0.0.1:5000/api/delete_file", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ path: fpath })
                    }).catch(() => {});
                    overlay.remove();
                };

                // Keep → just dismiss
                document.getElementById("sg-keep-btn").onclick = () => {
                    overlay.remove();
                };
            },
            args: [filename, verdict, absolutePath, downloadId]
        }).catch(err => console.warn("[StegoGuard] Could not inject modal:", err));
    });
}

// ─── Notification (OS-level) ──────────────────────────────────────────────────
function showNotification(title, message) {
    chrome.notifications.create({
        type: 'basic',
        iconUrl: 'icons/icon128.png',
        title: title,
        message: message,
        priority: 2
    });
}

// ─── Persist blocked file log ─────────────────────────────────────────────────
function logBlockedFile(filename, verdict, type) {
    chrome.storage.local.get(["blockedLogs"], (res) => {
        const logs = res.blockedLogs || [];
        logs.unshift({
            filename, verdict, type,
            timestamp: new Date().toISOString()
        });
        chrome.storage.local.set({ blockedLogs: logs.slice(0, 20) });
    });
}
