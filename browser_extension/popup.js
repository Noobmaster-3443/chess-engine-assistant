document.addEventListener("DOMContentLoaded", () => {
  const VALID_THEMES = new Set(["obsidian", "midnight", "lichess", "pearl"]);

  const statusBadge = document.getElementById("statusBadge");
  const statusText = document.getElementById("statusText");
  const toggleEnabled = document.getElementById("toggleEnabled");
  const toggleEvalBar = document.getElementById("toggleEvalBar");
  const toggleBadge = document.getElementById("toggleBadge");
  const toggleQuickMove = document.getElementById("toggleQuickMove");
  const engineSelect = document.getElementById("engineSelect");
  const activeEloTag = document.getElementById("activeEloTag");
  const turnMode = document.getElementById("turnMode");
  const depthInput = document.getElementById("depthInput");
  const multipvInput = document.getElementById("multipvInput");
  const analyzeNowBtn = document.getElementById("analyzeNowBtn");
  const movesBox = document.getElementById("movesBox");
  const slotsCard = document.getElementById("slotsCard");
  const slotsGrid = document.getElementById("slotsGrid");
  const themeButtons = Array.from(document.querySelectorAll("[data-theme-choice]"));

  function applyTheme(themeKey) {
    const key = VALID_THEMES.has(themeKey) ? themeKey : "obsidian";
    document.documentElement.setAttribute("data-theme", key);
    themeButtons.forEach((btn) => {
      const isMatch = btn.getAttribute("data-theme-choice") === key;
      btn.classList.toggle("active", isMatch);
      btn.setAttribute("aria-pressed", String(isMatch));
    });
  }

  function withActiveTab(callback) {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]?.id) callback(tabs[0].id);
    });
  }

  function setStatus(online, label) {
    statusBadge.className = online ? "status online" : "status offline";
    statusText.textContent = label;
  }

  function renderLines(lines, boardStatus) {
    movesBox.textContent = "";
    if (lines && lines.length > 0) {
      lines.forEach((l, idx) => {
        const row = document.createElement("div");
        row.className = idx === 0 ? "move-item is-top" : "move-item";

        const rankEl = document.createElement("span");
        rankEl.className = "move-rank";
        rankEl.textContent = `#${l.rank || idx + 1}`;

        const moveEl = document.createElement("span");
        moveEl.className = "move-san";
        moveEl.textContent = l.move || "-";

        const scoreEl = document.createElement("span");
        scoreEl.className = "move-score";
        scoreEl.textContent =
          l.score_type === "mate"
            ? `M${l.score}`
            : `${l.score >= 0 ? "+" : ""}${(l.score / 100).toFixed(2)}`;

        const depthEl = document.createElement("span");
        depthEl.className = "move-depth";
        depthEl.textContent = `d${l.depth ?? 0}`;

        row.appendChild(rankEl);
        row.appendChild(moveEl);
        row.appendChild(scoreEl);
        row.appendChild(depthEl);
        movesBox.appendChild(row);
      });
    } else if (boardStatus) {
      const note = document.createElement("div");
      note.className = "move-empty status-note";
      note.textContent = boardStatus;
      movesBox.appendChild(note);
    } else {
      const empty = document.createElement("div");
      empty.className = "move-empty";
      empty.textContent = "กำลังตรวจสอบกระดาน...";
      movesBox.appendChild(empty);
    }
  }

  function renderSlots(keybinds, engines, activeId) {
    if (!slotsCard || !slotsGrid) return;
    const assigned = (keybinds || []).filter((kb) => kb.engine_id && engines.some((e) => e.id === kb.engine_id));
    if (assigned.length === 0) {
      slotsCard.style.display = "none";
      return;
    }
    slotsCard.style.display = "block";
    slotsGrid.textContent = "";
    assigned.forEach((kb) => {
      const eng = engines.find((e) => e.id === kb.engine_id);
      if (!eng) return;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = eng.id === activeId ? "slot-btn active" : "slot-btn";

      const nameEl = document.createElement("span");
      nameEl.className = "slot-name";
      nameEl.textContent = eng.name;
      btn.appendChild(nameEl);

      if (kb.key) {
        const keyEl = document.createElement("span");
        keyEl.className = "slot-key";
        keyEl.textContent = kb.key;
        btn.appendChild(keyEl);
      }

      btn.addEventListener("click", () => {
        withActiveTab((tabId) => {
          chrome.tabs.sendMessage(
            tabId,
            {
              type: "SEND_SERVER",
              payload: {
                type: "select_engine",
                engine_id: eng.id,
                slot: kb.slot,
                key: kb.key || "",
                source: "popup"
              }
            },
            () => setTimeout(refreshStatus, 500)
          );
        });
      });
      slotsGrid.appendChild(btn);
    });
  }

  function refreshStatus() {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, { type: "GET_STATUS" }, (res) => {
        if (chrome.runtime.lastError || !res) {
          setStatus(false, "Not on Chess.com");
          return;
        }

        if (res.connected) {
          setStatus(true, "Connected");
        } else {
          setStatus(false, "Offline");
        }

        toggleEnabled.checked = !!res.prefs.enabled;
        toggleEvalBar.checked = res.prefs.showEvalBar !== false;
        toggleBadge.checked = !!res.prefs.showBadge;
        if (toggleQuickMove) toggleQuickMove.checked = !!res.prefs.quickMove;
        turnMode.value = res.prefs.turnMode || "auto";

        const st = res.serverState || {};
        const resolvedTheme = res.prefs.theme || st.settings?.theme || "obsidian";
        applyTheme(resolvedTheme);

        const engines = st.engines || [];
        engineSelect.textContent = "";
        let activeEngine = null;
        if (engines.length === 0) {
          const opt = document.createElement("option");
          opt.value = "";
          opt.textContent = "-- เพิ่มเอนจินใน Studio --";
          engineSelect.appendChild(opt);
        } else {
          engines.forEach((e) => {
            const opt = document.createElement("option");
            opt.value = e.id;
            opt.textContent = e.name;
            if (e.id === st.active_engine_id) {
              opt.selected = true;
              activeEngine = e;
            }
            engineSelect.appendChild(opt);
          });
        }
        activeEloTag.textContent = activeEngine?.elo ? `ELO ${activeEngine.elo}` : "";

        if (st.settings) {
          depthInput.value = st.settings.depth || 16;
          multipvInput.value = st.settings.multipv || 2;
        }

        renderSlots(st.keybinds || [], engines, st.active_engine_id);
        renderLines(res.lines || [], res.boardStatus);
      });
    });
  }

  function sendPrefs(extra = {}) {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, {
        type: "UPDATE_PREFS",
        prefs: {
          enabled: toggleEnabled.checked,
          showEvalBar: toggleEvalBar.checked,
          showBadge: toggleBadge.checked,
          quickMove: toggleQuickMove ? toggleQuickMove.checked : false,
          turnMode: turnMode.value,
          ...extra
        }
      });
    });
  }

  toggleEnabled.addEventListener("change", () => sendPrefs());
  toggleEvalBar.addEventListener("change", () => sendPrefs());
  toggleBadge.addEventListener("change", () => sendPrefs());
  if (toggleQuickMove) toggleQuickMove.addEventListener("change", () => sendPrefs());
  turnMode.addEventListener("change", () => sendPrefs());

  themeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const themeKey = btn.getAttribute("data-theme-choice");
      if (!VALID_THEMES.has(themeKey)) return;
      applyTheme(themeKey);
      chrome.storage.local.set({ theme: themeKey });
      sendPrefs({ theme: themeKey });
      withActiveTab((tabId) => {
        chrome.tabs.sendMessage(tabId, {
          type: "SEND_SERVER",
          payload: { type: "update_settings", theme: themeKey }
        });
      });
    });
  });

  analyzeNowBtn.addEventListener("click", () => {
    const labelSpan = analyzeNowBtn.querySelector("span:last-child");
    if (labelSpan) labelSpan.textContent = "กำลังวิเคราะห์...";
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(tabId, { type: "FORCE_ANALYZE" }, () => {
        setTimeout(() => {
          if (labelSpan) labelSpan.textContent = "วิเคราะห์กระดานตอนนี้";
          refreshStatus();
        }, 550);
      });
    });
  });

  engineSelect.addEventListener("change", () => {
    if (!engineSelect.value) return;
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(
        tabId,
        {
          type: "SEND_SERVER",
          payload: { type: "select_engine", engine_id: engineSelect.value }
        },
        () => setTimeout(refreshStatus, 600)
      );
    });
  });

  function sendSettings() {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(
        tabId,
        {
          type: "SEND_SERVER",
          payload: {
            type: "update_settings",
            depth: Math.min(35, Math.max(1, parseInt(depthInput.value, 10) || 16)),
            multipv: Math.min(3, Math.max(1, parseInt(multipvInput.value, 10) || 2))
          }
        },
        () => setTimeout(refreshStatus, 600)
      );
    });
  }

  depthInput.addEventListener("change", sendSettings);
  multipvInput.addEventListener("change", sendSettings);

  // Immediately paint stored theme before async status arrives
  chrome.storage.local.get(["theme"], (stored) => {
    if (stored.theme) applyTheme(stored.theme);
    refreshStatus();
  });
});
