document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.getElementById("toggle-scan");
    const statusBadge = document.getElementById("api-status");
    const logsContainer = document.getElementById("logs");

    // Load initial state
    chrome.storage.local.get(["stegoGuardEnabled", "blockedLogs"], (res) => {
        if (res.stegoGuardEnabled !== undefined) {
            toggle.checked = res.stegoGuardEnabled;
        }

        renderLogs(res.blockedLogs || []);
    });

    // Handle toggle change
    toggle.addEventListener("change", (e) => {
        chrome.storage.local.set({ stegoGuardEnabled: e.target.checked });
    });

    // Check API Status
    async function checkApiStatus() {
        try {
            // A simple GET request to the local Flask server to check if it's up
            // (We assume the server handles GET / or we can just fetch some known route,
            // or we just try a POST to /api/predict/image with no file and expect a 400 not a Network Error)
            const res = await fetch("http://127.0.0.1:5000/api/predict/image", { method: "POST" });

            // If we get a response (even a 400 Bad Request because of missing file), the server is online
            if (res.ok || res.status === 400) {
                statusBadge.textContent = "API ONLINE";
                statusBadge.className = "status-badge";
            } else {
                statusBadge.textContent = "API OFFLINE";
                statusBadge.className = "status-badge offline";
            }
        } catch (err) {
            statusBadge.textContent = "API OFFLINE";
            statusBadge.className = "status-badge offline";
        }
    }

    function renderLogs(logs) {
        if (logs.length === 0) {
            logsContainer.innerHTML = '<div class="empty-logs">No threats blocked yet.</div>';
            return;
        }

        logsContainer.innerHTML = "";
        logs.forEach(log => {
            const div = document.createElement("div");
            const isSusp = log.verdict.toUpperCase() === "SUSPICIOUS";
            div.className = `log-item ${isSusp ? 'suspicious' : ''}`;

            const time = new Date(log.timestamp).toLocaleTimeString();

            div.innerHTML = `
                <strong>${isSusp ? '⚠️ SUSPICIOUS' : '🚨 MALICIOUS'} (${log.type.toUpperCase()})</strong>
                ${log.filename}
                <span class="log-time">${time}</span>
            `;
            logsContainer.appendChild(div);
        });
    }

    // Refresh logs when changed via storage by background script
    chrome.storage.onChanged.addListener((changes, area) => {
        if (area === "local" && changes.blockedLogs) {
            renderLogs(changes.blockedLogs.newValue);
        }
    });

    checkApiStatus();
});
