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
            // Check if the backend is online using the silent health route
            const res = await fetch("http://127.0.0.1:5000/api/health", { method: "GET" });

            if (res.ok) {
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
