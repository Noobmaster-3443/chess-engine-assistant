document.addEventListener("DOMContentLoaded", () => {
  const VALID_THEMES = new Set(["obsidian", "midnight", "lichess", "pearl"]);

  const statusBadge = document.getElementById("statusBadge");
  const statusText = document.getElementById("statusText");
  const toggleEnabled = document.getElementById("toggleEnabled");
  const toggleEvalBar = document.getElementById("toggleEvalBar");
  const toggleBadge = document.getElementById("toggleBadge");
  const toggleQuickMove = document.getElementById("toggleQuickMove");
  const toggleAutoPlay = document.getElementById("toggleAutoPlay");
  const autoStateChip = document.getElementById("autoStateChip");
  const autoOptionsBox = document.getElementById("autoOptionsBox");
  const autoPlayMode = document.getElementById("autoPlayMode");
  const autoPlayMinDepth = document.getElementById("autoPlayMinDepth");
  const autoPlayMinDelay = document.getElementById("autoPlayMinDelay");
  const autoPlayMaxDelay = document.getElementById("autoPlayMaxDelay");
  const autoPlayMaxCpLoss = document.getElementById("autoPlayMaxCpLoss");
  const autoCpLossWrap = document.getElementById("autoCpLossWrap");
  const autoCustomDelayWrap = document.getElementById("autoCustomDelayWrap");
  const toggleAutoPersistent = document.getElementById("toggleAutoPersistent");
  const toggleAutoNextGame = document.getElementById("toggleAutoNextGame");
  const autoNextOptionsBox = document.getElementById("autoNextOptionsBox");
  const autoNextType = document.getElementById("autoNextType");
  const autoNextDelay = document.getElementById("autoNextDelay");
  const autoMaxGames = document.getElementById("autoMaxGames");
  const autoClockText = document.getElementById("autoClockText");
  const autoGamesText = document.getElementById("autoGamesText");
  const toggleScheduler = document.getElementById("toggleScheduler");
  const schedStateChip = document.getElementById("schedStateChip");
  const schedOptionsBox = document.getElementById("schedOptionsBox");
  const schedTotal = document.getElementById("schedTotal");
  const schedTargetWins = document.getElementById("schedTargetWins");
  const schedTargetLosses = document.getElementById("schedTargetLosses");
  const schedPattern = document.getElementById("schedPattern");
  const schedWinEngine = document.getElementById("schedWinEngine");
  const schedLoseEngine = document.getElementById("schedLoseEngine");
  const schedProgressText = document.getElementById("schedProgressText");
  const schedResetBtn = document.getElementById("schedResetBtn");
  let autoPollTimer = null;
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

  function populateEngineOptions(selectEl, engines, selectedId, emptyLabel) {
    if (!selectEl) return;
    selectEl.textContent = "";
    const emptyOpt = document.createElement("option");
    emptyOpt.value = "";
    emptyOpt.textContent = emptyLabel;
    selectEl.appendChild(emptyOpt);
    engines.forEach((e) => {
      const opt = document.createElement("option");
      opt.value = e.id;
      opt.textContent = e.name;
      if (e.id === selectedId) opt.selected = true;
      selectEl.appendChild(opt);
    });
  }

  function renderScheduler(sched, engines) {
    if (!toggleScheduler || !sched) return;
    const enabled = !!sched.enabled;
    toggleScheduler.checked = enabled;
    if (schedOptionsBox) schedOptionsBox.classList.toggle("is-disabled", !enabled);
    if (schedTotal && document.activeElement !== schedTotal) {
      schedTotal.value = sched.total_games ?? 100;
    }
    if (schedTargetWins && document.activeElement !== schedTargetWins) {
      schedTargetWins.value = sched.target_wins ?? 50;
    }
    if (schedTargetLosses && document.activeElement !== schedTargetLosses) {
      schedTargetLosses.value = sched.target_losses ?? 50;
    }
    if (schedPattern && sched.pattern && document.activeElement !== schedPattern) {
      schedPattern.value = sched.pattern;
    }
    if (document.activeElement !== schedWinEngine) {
      populateEngineOptions(schedWinEngine, engines, sched.win_engine_id || "", "-- เลือก --");
    }
    if (document.activeElement !== schedLoseEngine) {
      populateEngineOptions(schedLoseEngine, engines, sched.lose_engine_id || "", "-- เลือก --");
    }

    if (schedStateChip) {
      schedStateChip.className = "auto-state-chip";
      if (!enabled) {
        schedStateChip.textContent = "OFF";
      } else if (sched.complete) {
        schedStateChip.textContent = "DONE";
        schedStateChip.classList.add("is-on");
      } else {
        const tgt = String(sched.current_target || "win").toUpperCase();
        schedStateChip.textContent = `NEXT: ${tgt}`;
        schedStateChip.classList.add(tgt === "WIN" ? "is-on" : "is-warn");
      }
    }
    if (schedProgressText) {
      schedProgressText.textContent = `${sched.played || 0}/${sched.total_games || 0} · W:${sched.wins || 0} L:${sched.losses || 0} D:${sched.draws || 0}`;
    }
  }

  function sendSchedulerUpdate(extra = {}) {
    const payload = {
      enabled: toggleScheduler ? toggleScheduler.checked : false,
      total_games: Math.max(1, Math.min(10000, parseInt(schedTotal?.value, 10) || 100)),
      target_wins: Math.max(0, Math.min(10000, parseInt(schedTargetWins?.value, 10) || 0)),
      target_losses: Math.max(0, Math.min(10000, parseInt(schedTargetLosses?.value, 10) || 0)),
      pattern: schedPattern ? schedPattern.value : "strict_alternating",
      win_engine_id: schedWinEngine ? schedWinEngine.value : "",
      lose_engine_id: schedLoseEngine ? schedLoseEngine.value : "",
      ...extra
    };
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(
        tabId,
        {
          type: "SEND_SERVER",
          payload: { type: "update_session_scheduler", scheduler: payload }
        },
        () => setTimeout(refreshStatus, 450)
      );
    });
  }

  function formatClockSec(sec) {
    if (typeof sec !== "number" || !Number.isFinite(sec)) return "--";
    const total = Math.max(0, Math.floor(sec));
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  }

  function syncAutoFieldVisibility() {
    const mode = autoPlayMode ? autoPlayMode.value : "blitz";
    if (autoCustomDelayWrap) {
      autoCustomDelayWrap.style.display = mode === "custom" ? "grid" : "none";
    }
    if (autoCpLossWrap) {
      autoCpLossWrap.style.display = mode === "fast" ? "none" : "flex";
    }
    if (autoNextOptionsBox && toggleAutoNextGame) {
      autoNextOptionsBox.style.display = toggleAutoNextGame.checked ? "block" : "none";
    }
  }

  function updateAutoChip(autoOn, state, note, extra = {}) {
    if (!autoStateChip) return;
    const label = state || (autoOn ? "WAITING" : "OFF");
    let displayNote = note;
    if (label === "NEXT_GAME_WAIT" && extra.nextGameInMs > 0) {
      displayNote = `${(extra.nextGameInMs / 1000).toFixed(1)}s`;
    }
    autoStateChip.textContent = displayNote && autoOn ? `${label} · ${displayNote}` : label;
    autoStateChip.className = "auto-state-chip";
    if (autoOn) autoStateChip.classList.add("is-on");
    else if (label === "STOPPED") autoStateChip.classList.add("is-warn");
    if (autoOptionsBox) autoOptionsBox.classList.toggle("is-disabled", !autoOn);
    if (autoClockText && "clockSec" in extra) {
      autoClockText.textContent = `Clock: ${formatClockSec(extra.clockSec)}`;
    }
    if (autoGamesText && typeof extra.gamesPlayedCount === "number") {
      const lim = parseInt(autoMaxGames?.value, 10) || 0;
      autoGamesText.textContent = lim > 0 ? `Games: ${extra.gamesPlayedCount}/${lim}` : `Games: ${extra.gamesPlayedCount}`;
    }
    syncAutoFieldVisibility();
    if (autoOn && !autoPollTimer) {
      autoPollTimer = setInterval(refreshStatus, 800);
    } else if (!autoOn && autoPollTimer) {
      clearInterval(autoPollTimer);
      autoPollTimer = null;
    }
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
        if (toggleAutoPlay) toggleAutoPlay.checked = !!res.prefs.autoPlay;
        if (autoPlayMode && res.prefs.autoPlayMode) autoPlayMode.value = res.prefs.autoPlayMode;
        if (autoPlayMinDepth && res.prefs.autoPlayMinDepth) autoPlayMinDepth.value = res.prefs.autoPlayMinDepth;
        if (autoPlayMinDelay && typeof res.prefs.autoPlayMinDelay === "number") {
          autoPlayMinDelay.value = (res.prefs.autoPlayMinDelay / 1000).toFixed(1);
        }
        if (autoPlayMaxDelay && typeof res.prefs.autoPlayMaxDelay === "number") {
          autoPlayMaxDelay.value = (res.prefs.autoPlayMaxDelay / 1000).toFixed(1);
        }
        if (autoPlayMaxCpLoss && typeof res.prefs.autoPlayMaxCpLoss === "number") {
          autoPlayMaxCpLoss.value = res.prefs.autoPlayMaxCpLoss;
        }
        if (toggleAutoPersistent) toggleAutoPersistent.checked = !!res.prefs.autoPlayPersistent;
        if (toggleAutoNextGame) toggleAutoNextGame.checked = !!res.prefs.autoNextGame;
        if (autoNextType && res.prefs.autoNextType) autoNextType.value = res.prefs.autoNextType;
        if (autoNextDelay && typeof res.prefs.autoNextDelay === "number") {
          autoNextDelay.value = (res.prefs.autoNextDelay / 1000).toFixed(1);
        }
        if (autoMaxGames && typeof res.prefs.autoMaxGames === "number") {
          autoMaxGames.value = res.prefs.autoMaxGames;
        }
        updateAutoChip(!!res.prefs.autoPlay, res.autoState, res.autoStatusNote, {
          clockSec: res.clockSec,
          gamesPlayedCount: res.gamesPlayedCount,
          nextGameInMs: res.nextGameInMs
        });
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
        renderScheduler(st.session_scheduler || {}, engines);
        renderLines(res.lines || [], res.boardStatus);
      });
    });
  }

  function buildAutoPlayPrefs() {
    const minSec = Math.max(0.1, Math.min(10, parseFloat(autoPlayMinDelay?.value) || 0.6));
    const maxSec = Math.max(minSec, Math.min(20, parseFloat(autoPlayMaxDelay?.value) || 1.8));
    if (autoPlayMaxDelay && parseFloat(autoPlayMaxDelay.value) < minSec) {
      autoPlayMaxDelay.value = minSec.toFixed(1);
    }
    const nextSec = Math.max(1, Math.min(30, parseFloat(autoNextDelay?.value) || 3.0));
    const maxGamesVal = Math.max(0, Math.min(200, parseInt(autoMaxGames?.value, 10) || 0));
    return {
      autoPlayMode: autoPlayMode ? autoPlayMode.value : "blitz",
      autoPlayMinDepth: Math.max(1, Math.min(30, parseInt(autoPlayMinDepth?.value, 10) || 10)),
      autoPlayMinDelay: Math.round(minSec * 1000),
      autoPlayMaxDelay: Math.round(maxSec * 1000),
      autoPlayMaxCpLoss: Math.max(0, Math.min(300, parseInt(autoPlayMaxCpLoss?.value, 10) || 0)),
      autoPlayPersistent: toggleAutoPersistent ? toggleAutoPersistent.checked : false,
      autoNextGame: toggleAutoNextGame ? toggleAutoNextGame.checked : false,
      autoNextType: autoNextType ? autoNextType.value : "new",
      autoNextDelay: Math.round(nextSec * 1000),
      autoMaxGames: maxGamesVal
    };
  }

  function sendPrefs(extra = {}) {
    withActiveTab((tabId) => {
      chrome.tabs.sendMessage(
        tabId,
        {
          type: "UPDATE_PREFS",
          prefs: {
            enabled: toggleEnabled.checked,
            showEvalBar: toggleEvalBar.checked,
            showBadge: toggleBadge.checked,
            quickMove: toggleQuickMove ? toggleQuickMove.checked : false,
            ...buildAutoPlayPrefs(),
            turnMode: turnMode.value,
            ...extra
          }
        },
        (res) => {
          if (res && typeof res.autoPlay === "boolean") {
            if (toggleAutoPlay) toggleAutoPlay.checked = res.autoPlay;
            updateAutoChip(res.autoPlay, res.autoState, "");
          }
        }
      );
    });
  }

  toggleEnabled.addEventListener("change", () => sendPrefs());
  toggleEvalBar.addEventListener("change", () => sendPrefs());
  toggleBadge.addEventListener("change", () => sendPrefs());
  if (toggleQuickMove) toggleQuickMove.addEventListener("change", () => sendPrefs());
  if (toggleAutoPlay) {
    toggleAutoPlay.addEventListener("change", () => {
      sendPrefs({ autoPlay: toggleAutoPlay.checked });
    });
  }
  if (autoPlayMode) {
    autoPlayMode.addEventListener("change", () => {
      syncAutoFieldVisibility();
      sendPrefs();
    });
  }
  if (autoPlayMinDepth) autoPlayMinDepth.addEventListener("change", () => sendPrefs());
  if (autoPlayMinDelay) autoPlayMinDelay.addEventListener("change", () => sendPrefs());
  if (autoPlayMaxDelay) autoPlayMaxDelay.addEventListener("change", () => sendPrefs());
  if (autoPlayMaxCpLoss) autoPlayMaxCpLoss.addEventListener("change", () => sendPrefs());
  if (toggleAutoPersistent) toggleAutoPersistent.addEventListener("change", () => sendPrefs());
  if (toggleAutoNextGame) {
    toggleAutoNextGame.addEventListener("change", () => {
      syncAutoFieldVisibility();
      sendPrefs();
    });
  }
  if (autoNextType) autoNextType.addEventListener("change", () => sendPrefs());
  if (autoNextDelay) autoNextDelay.addEventListener("change", () => sendPrefs());
  if (autoMaxGames) autoMaxGames.addEventListener("change", () => sendPrefs());
  if (toggleScheduler) toggleScheduler.addEventListener("change", () => sendSchedulerUpdate());
  if (schedTotal) schedTotal.addEventListener("change", () => sendSchedulerUpdate());
  if (schedTargetWins) schedTargetWins.addEventListener("change", () => sendSchedulerUpdate());
  if (schedTargetLosses) schedTargetLosses.addEventListener("change", () => sendSchedulerUpdate());
  if (schedPattern) schedPattern.addEventListener("change", () => sendSchedulerUpdate());
  if (schedWinEngine) schedWinEngine.addEventListener("change", () => sendSchedulerUpdate());
  if (schedLoseEngine) schedLoseEngine.addEventListener("change", () => sendSchedulerUpdate());
  if (schedResetBtn) {
    schedResetBtn.addEventListener("click", () => {
      withActiveTab((tabId) => {
        chrome.tabs.sendMessage(
          tabId,
          { type: "SEND_SERVER", payload: { type: "session_reset" } },
          () => setTimeout(refreshStatus, 450)
        );
      });
    });
  }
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
