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
    return null;
}

// 1. Wait for the download to complete, then scan the local file on disk
chrome.downloads.onChanged.addListener((delta) => {
    if (!isExtensionEnabled) return;

    // We only care when a download finishes successfully
    if (delta.state && delta.state.current === "complete") {

        // Fetch the full download item details to get the final absolute filename
        chrome.downloads.search({ id: delta.id }, async (results) => {
            if (!results || results.length === 0) return;
            const downloadItem = results[0];

            // In Chrome, 'filename' is the absolute path on the user's OS
            const absolutePath = downloadItem.filename;
            if (!absolutePath) return;

            const fileType = getFileType(absolutePath);
            if (!fileType) return; // Not a supported file type

            console.log(`[StegoGuard] Download complete. Scanning local file: ${absolutePath}`);

            try {
                // Send the local absolute path to the Python backend to scan directly from disk!
                const apiRes = await fetch("http://127.0.0.1:5000/api/scan_local", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        path: absolutePath,
                        type: fileType
                    })
                });

                if (!apiRes.ok) {
                    const errText = await apiRes.text();
                    console.warn("[StegoGuard] Local scan API error:", errText);
                    return;
                }

                const result = await apiRes.json();
                const verdict = result.verdict ? result.verdict.toUpperCase() : "CLEAN";
                const wasDeleted = result.deleted === true;

                if (verdict === "STEGO" || verdict === "MALICIOUS" || verdict === "SUSPICIOUS") {
                    console.warn(`[StegoGuard] BLOCKED/DELETED: ${absolutePath} -> ${verdict}`);
                    const actionText = wasDeleted ? "deleted from your computer" : "flagged";
                    showNotification(
                        "Stegomalware Blocked!",
                        `StegoGuard detected a threat and ${actionText}:\n${absolutePath.split(/[\\/]/).pop()}`
                    );
                    showInScreenAlert(absolutePath.split(/[\\/]/).pop(), verdict, actionText);
                    logBlockedFile(absolutePath.split(/[\\/]/).pop(), verdict, fileType);
                } else {
                    console.log(`[StegoGuard] FILE IS CLEAN: ${absolutePath}`);
                }

            } catch (err) {
                console.error("[StegoGuard] Scan failed entirely:", err);
            }
        });
    }
});

function showNotification(title, message) {
    chrome.notifications.create({
        type: 'basic',
        iconUrl: 'icons/icon128.png',
        title: title,
        message: message,
        priority: 2
    });
}

function showInScreenAlert(filename, verdict, actionText) {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (!tabs || tabs.length === 0) return;

        chrome.scripting.executeScript({
            target: { tabId: tabs[0].id },
            func: (fname, vdict, atext) => {
                const div = document.createElement("div");
                div.id = "stego-guard-alert-modal";
                Object.assign(div.style, {
                    position: "fixed", top: "0", left: "0", width: "100vw", height: "100vh",
                    backgroundColor: "rgba(0,0,0,0.85)", zIndex: "2147483647",
                    display: "flex", alignItems: "center", justifyContent: "center",
                    backdropFilter: "blur(5px)", fontFamily: "system-ui, -apple-system, sans-serif"
                });

                const isSusp = vdict === "SUSPICIOUS";
                const color = isSusp ? "#ffbd2e" : "#ff3366";
                const icon = isSusp ? "⚠️" : "🚨";

                div.innerHTML = `
                    <div style="background: #0d1117; border: 1px solid ${color}; border-radius: 16px; padding: 32px; max-width: 400px; text-align: center; box-shadow: 0 0 40px ${color}40; animation: popupAnim 0.3s ease-out">
                        <style>
                            @keyframes popupAnim { from { transform: scale(0.9); opacity: 0; } to { transform: scale(1); opacity: 1; } }
                        </style>
                        <div style="font-size: 48px; margin-bottom: 16px;">${icon}</div>
                        <h2 style="color: #fff; margin: 0 0 8px 0; font-size: 24px; font-weight: 800;">Stego Threat Blocked!</h2>
                        <div style="color: ${color}; font-weight: 800; font-size: 14px; text-transform: uppercase; margin-bottom: 20px; padding: 6px 14px; background: ${color}15; border-radius: 20px; display: inline-block;">
                            ${vdict} DETECTED
                        </div>
                        <p style="color: #c9d1d9; font-size: 15px; line-height: 1.5; margin-bottom: 24px;">
                            StegoGuard detected a hidden payload and <b>${atext}</b> to protect your system.
                        </p>
                        <div style="background: rgba(255,255,255,0.05); padding: 12px; border-radius: 8px; font-family: monospace; font-size: 13px; color: #8b949e; word-break: break-all; margin-bottom: 24px; border: 1px solid rgba(255,255,255,0.1);">
                            📄 ${fname}
                        </div>
                        <button id="stegoguard-dismiss-btn" style="background: ${color}; color: #000; border: none; padding: 14px 24px; border-radius: 8px; font-weight: 800; font-size: 15px; cursor: pointer; width: 100%; transition: opacity 0.2s;">
                            Got it, stay safe
                        </button>
                    </div>
                `;

                document.body.appendChild(div);
                document.getElementById("stegoguard-dismiss-btn").onclick = () => div.remove();
            },
            args: [filename, verdict, actionText]
        }).catch(err => console.warn("[StegoGuard] Could not inject modal:", err));
    });
}

function logBlockedFile(filename, verdict, type) {
    chrome.storage.local.get(["blockedLogs"], (res) => {
        const logs = res.blockedLogs || [];
        logs.unshift({
            filename,
            verdict,
            type,
            timestamp: new Date().toISOString()
        });
        // Keep only last 20
        chrome.storage.local.set({ blockedLogs: logs.slice(0, 20) });
    });
}
