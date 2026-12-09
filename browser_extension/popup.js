document.addEventListener("DOMContentLoaded", () => {
  const statusBadge = document.getElementById("statusBadge");
  const toggleEnabled = document.getElementById("toggleEnabled");
  const toggleEvalBar = document.getElementById("toggleEvalBar");
  const toggleBadge = document.getElementById("toggleBadge");
  const engineSelect = document.getElementById("engineSelect");
  const turnMode = document.getElementById("turnMode");
  const depthInput = document.getElementById("depthInput");
  const multipvInput = document.getElementById("multipvInput");
  const analyzeNowBtn = document.getElementById("analyzeNowBtn");
  const movesBox = document.getElementById("movesBox");

  function withActiveTab(callback) {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]?.id) callback(tabs[0].id);
    });
  }

  function refreshStatus() {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, { type: "GET_STATUS" }, (res) => {
        if (chrome.runtime.lastError || !res) {
          statusBadge.textContent = "Not on Chess.com";
          statusBadge.className = "status offline";
          return;
        }

        if (res.connected) {
          statusBadge.textContent = "Connected";
          statusBadge.className = "status online";
        } else {
          statusBadge.textContent = "Server Offline";
          statusBadge.className = "status offline";
        }

        toggleEnabled.checked = !!res.prefs.enabled;
        toggleEvalBar.checked = res.prefs.showEvalBar !== false;
        toggleBadge.checked = !!res.prefs.showBadge;
        turnMode.value = res.prefs.turnMode || "auto";

        const st = res.serverState || {};
        const engines = st.engines || [];
        engineSelect.innerHTML = "";
        if (engines.length === 0) {
          const opt = document.createElement("option");
          opt.value = "";
          opt.textContent = "-- เพิ่มเอนจินใน server.py --";
          engineSelect.appendChild(opt);
        } else {
          engines.forEach((e) => {
            const opt = document.createElement("option");
            opt.value = e.id;
            opt.textContent = e.name;
            if (e.id === st.active_engine_id) opt.selected = true;
            engineSelect.appendChild(opt);
          });
        }

        if (st.settings) {
          depthInput.value = st.settings.depth || 16;
          multipvInput.value = st.settings.multipv || 2;
        }

        const lines = res.lines || [];
        if (lines.length > 0) {
          movesBox.innerHTML = lines
            .map((l) => {
              const sc =
                l.score_type === "mate"
                  ? `M${l.score}`
                  : `${l.score >= 0 ? "+" : ""}${(l.score / 100).toFixed(2)}`;
              return `<div class="move-item"><span>#${l.rank} <b>${l.move}</b></span><span style="color:#00e5c3;">${sc} (d${l.depth})</span></div>`;
            })
            .join("");
        } else if (res.boardStatus) {
          movesBox.innerHTML = `<div style="color:#38bdf8;">${res.boardStatus}</div>`;
        }
      });
    });
  }

  function sendPrefs() {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, {
        type: "UPDATE_PREFS",
        prefs: {
          enabled: toggleEnabled.checked,
          showEvalBar: toggleEvalBar.checked,
          showBadge: toggleBadge.checked,
          turnMode: turnMode.value
        }
      });
    });
  }

  toggleEnabled.addEventListener("change", sendPrefs);
  toggleEvalBar.addEventListener("change", sendPrefs);
  toggleBadge.addEventListener("change", sendPrefs);
  turnMode.addEventListener("change", sendPrefs);

  analyzeNowBtn.addEventListener("click", () => {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, { type: "FORCE_ANALYZE" }, () => {
        setTimeout(refreshStatus, 600);
      });
    });
  });

  engineSelect.addEventListener("change", () => {
    if (!engineSelect.value) return;
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, {
        type: "SEND_SERVER",
        payload: { type: "select_engine", engine_id: engineSelect.value }
      }, () => setTimeout(refreshStatus, 600));
    });
  });

  function sendSettings() {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, {
        type: "SEND_SERVER",
        payload: {
          type: "update_settings",
          depth: parseInt(depthInput.value, 10) || 16,
          multipv: Math.min(3, Math.max(1, parseInt(multipvInput.value, 10) || 2))
        }
      }, () => setTimeout(refreshStatus, 600));
    });
  }

  depthInput.addEventListener("change", sendSettings);
  multipvInput.addEventListener("change", sendSettings);

  refreshStatus();
});
