(() => {
  const WS_URL = "ws://127.0.0.1:8765";

  // Lightweight Theme-Synced Vector Palettes (Zero-Blur Rendering)
  const THEME_PALETTES = {
    obsidian: {
      accent: "#10b981",
      secondary: "#22d3ee",
      pillBg: "rgba(13, 15, 20, 0.92)",
      pillText: "#f1f5f9",
      arrows: [
        { primary: "#10b981", secondary: "#22d3ee", core: "#ecfdf5", beamWidth: 13, coreWidth: 2.5, headScale: 1.0, opacity: 0.93 },
        { primary: "#22d3ee", secondary: "#3b82f6", core: "#e0f2fe", beamWidth: 9.5, coreWidth: 1.8, headScale: 0.82, opacity: 0.72 },
        { primary: "#a78bfa", secondary: "#6366f1", core: "#f5f3ff", beamWidth: 7.5, coreWidth: 1.4, headScale: 0.72, opacity: 0.58 }
      ]
    },
    midnight: {
      accent: "#38bdf8",
      secondary: "#818cf8",
      pillBg: "rgba(9, 13, 22, 0.92)",
      pillText: "#f8fafc",
      arrows: [
        { primary: "#00e5c3", secondary: "#38bdf8", core: "#ffffff", beamWidth: 13, coreWidth: 2.6, headScale: 1.0, opacity: 0.92 },
        { primary: "#38bdf8", secondary: "#818cf8", core: "#e0f2fe", beamWidth: 9.5, coreWidth: 1.8, headScale: 0.82, opacity: 0.72 },
        { primary: "#a855f7", secondary: "#ec4899", core: "#fae8ff", beamWidth: 7.5, coreWidth: 1.4, headScale: 0.72, opacity: 0.58 }
      ]
    },
    lichess: {
      accent: "#f59e0b",
      secondary: "#84cc16",
      pillBg: "rgba(22, 21, 18, 0.93)",
      pillText: "#f5f0e6",
      arrows: [
        { primary: "#f59e0b", secondary: "#fbbf24", core: "#fffbeb", beamWidth: 13, coreWidth: 2.4, headScale: 1.0, opacity: 0.93 },
        { primary: "#84cc16", secondary: "#22c55e", core: "#f7fee7", beamWidth: 9.5, coreWidth: 1.8, headScale: 0.82, opacity: 0.72 },
        { primary: "#fb923c", secondary: "#ef4444", core: "#fff7ed", beamWidth: 7.5, coreWidth: 1.4, headScale: 0.72, opacity: 0.58 }
      ]
    },
    pearl: {
      accent: "#059669",
      secondary: "#0284c7",
      pillBg: "rgba(255, 255, 255, 0.94)",
      pillText: "#0f172a",
      arrows: [
        { primary: "#059669", secondary: "#0284c7", core: "#ecfdf5", beamWidth: 13, coreWidth: 2.4, headScale: 1.0, opacity: 0.90 },
        { primary: "#0284c7", secondary: "#2563eb", core: "#e0f2fe", beamWidth: 9.5, coreWidth: 1.8, headScale: 0.82, opacity: 0.72 },
        { primary: "#7c3aed", secondary: "#6366f1", core: "#f5f3ff", beamWidth: 7.5, coreWidth: 1.4, headScale: 0.72, opacity: 0.58 }
      ]
    }
  };

  function getActiveThemeKey() {
    const key = userPrefs.theme || serverState?.settings?.theme || "obsidian";
    return THEME_PALETTES[key] ? key : "obsidian";
  }

  function getActivePalette() {
    return THEME_PALETTES[getActiveThemeKey()];
  }

  function syncElementThemes() {
    const key = getActiveThemeKey();
    const bar = document.getElementById("chess-engine-eval-bar");
    if (bar) bar.setAttribute("data-theme", key);
    const badge = document.getElementById("chess-engine-eval-badge");
    if (badge) badge.setAttribute("data-theme", key);
    const toast = document.getElementById("chess-engine-toast");
    if (toast) toast.setAttribute("data-theme", key);
  }

  let toastTimer = null;

  function showEngineToast(title, chipText = "") {
    let toast = document.getElementById("chess-engine-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "chess-engine-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      document.body.appendChild(toast);
    }
    toast.setAttribute("data-theme", getActiveThemeKey());
    toast.textContent = "";

    const icon = document.createElement("span");
    icon.className = "toast-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "⚡";
    toast.appendChild(icon);

    const titleEl = document.createElement("span");
    titleEl.className = "toast-title";
    titleEl.textContent = title;
    toast.appendChild(titleEl);

    if (chipText) {
      const chip = document.createElement("span");
      chip.className = "toast-chip";
      chip.textContent = chipText;
      toast.appendChild(chip);
    }

    // Force reflow so rapid consecutive switches animate cleanly
    void toast.offsetWidth;
    toast.classList.add("is-visible");

    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast.classList.remove("is-visible");
    }, 2400);
  }

  function formatKeyEventCombo(e) {
    const key = e.key || "";
    if (["Shift", "Control", "Alt", "Meta"].includes(key)) return null;
    const parts = [];
    if (e.ctrlKey) parts.push("Ctrl");
    if (e.altKey) parts.push("Alt");
    if (e.shiftKey) parts.push("Shift");
    if (e.metaKey) parts.push("Win");

    let keyName = key;
    if (keyName === " ") keyName = "Space";
    else if (keyName.length === 1) keyName = keyName.toUpperCase();
    else if (/^F\d{1,2}$/i.test(keyName)) keyName = keyName.toUpperCase();
    else if (e.code && e.code.startsWith("Digit")) keyName = e.code.slice(5);
    else if (e.code && e.code.startsWith("Key")) keyName = e.code.slice(3).toUpperCase();

    parts.push(keyName);
    return parts.join("+");
  }

  window.addEventListener("keydown", (e) => {
    if (e.repeat) return;
    const target = e.target;
    if (
      target &&
      (target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.tagName === "SELECT" ||
        target.isContentEditable)
    ) {
      return;
    }

    // Panic stop hotkey for Auto-Play (only intercepts Escape while Auto-Play is active)
    if (e.key === "Escape" && userPrefs.autoPlay) {
      e.preventDefault();
      e.stopPropagation();
      stopAutoPlay("หยุด Auto-Play ฉุกเฉิน", "Esc", "STOPPED");
      return;
    }

    // Quick Move (bare keys 1, 2, 3 — works with single line or MultiPV)
    if (
      userPrefs.quickMove &&
      !e.ctrlKey &&
      !e.altKey &&
      !e.metaKey &&
      !e.shiftKey &&
      (e.key === "1" || e.key === "2" || e.key === "3")
    ) {
      const idx = parseInt(e.key, 10) - 1;
      const line = currentLines.find((l) => l.rank === idx + 1) || currentLines[idx];
      if (!line || !line.move) {
        showEngineToast(`ไม่มีเส้นแนะนำ #${idx + 1}`, "Quick Move");
        return;
      }
      // Guard against stale arrows right after a board move before fresh analysis arrives
      const curPlacement = (lastRawFen || "").split(" ")[0];
      const anaPlacement = (lastAnalysisFen || "").split(" ")[0];
      if (curPlacement && anaPlacement && curPlacement !== anaPlacement) {
        showEngineToast("กำลังวิเคราะห์กระดานใหม่...", `รอสักครู่`);
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      window.postMessage(
        {
          source: "CHESS_ENGINE_DO_MOVE",
          move: line.move,
          rank: idx + 1,
          meta: { source: "quick", fenBefore: lastRawFen }
        },
        "*"
      );
      return;
    }

    const keybinds = serverState?.keybinds || [];
    const combo = formatKeyEventCombo(e);
    if (!combo) return;
    const norm = combo.toLowerCase();
    const matched = keybinds.find(
      (kb) => kb.engine_id && String(kb.key || "").trim().toLowerCase() === norm
    );
    if (matched) {
      if (ws && ws.readyState === WebSocket.OPEN) {
        e.preventDefault();
        ws.send(
          JSON.stringify({
            type: "select_engine",
            engine_id: matched.engine_id,
            slot: matched.slot,
            key: matched.key,
            source: "extension"
          })
        );
      }
      return;
    }

    // Toggle Auto-Play hotkey (Alt+A, only when not assigned to an engine slot)
    if (norm === "alt+a") {
      e.preventDefault();
      setAutoPlayEnabled(!userPrefs.autoPlay, "Alt+A");
    }
  });

  let ws = null;
  let reconnectTimer = null;
  let lastRawFen = "";
  let lastSentFen = "";
  let lastAnalysisFen = "";
  let lastBridgeFlipped = false;
  let lastBridgePlayingAs = null;
  let lastBridgeGameOver = false;
  let lastBridgeGameResult = null;
  let lastBridgeClockSec = null;
  let currentSessionGameId = "";
  let sessionGameEndSentForId = "";
  let sessionEndRetryTimer = null;
  let sessionEndRetryCount = 0;
  let lastBridgeGameUrl = "";
  let lastBridgeFullmove = 0;
  let currentLines = [];
  let serverState = { engines: [], active_engine_id: null, settings: { depth: 16, multipv: 2 } };
  let isConnected = false;
  let boardStatus = "กำลังค้นหากระดาน...";
  let cachedBoardEl = null;
  let resizeObserver = null;
  let syncScheduled = false;

  // Time Control Profiles for realistic thinking delays
  const TIME_PROFILES = {
    bullet: {
      label: "Bullet",
      opening: [400, 950],
      mid: [750, 2100],
      endgame: [400, 1000],
      deepChance: 0.10,
      deepRange: [2000, 3600],
      minDepthCap: 8,
      minFloorMs: 280,
      scramble: {
        under15: { range: [380, 800], floor: 300 },
        under10: { range: [300, 650], floor: 280 },
        under4: { range: [220, 450], floor: 200 }
      }
    },
    blitz: {
      label: "Blitz",
      opening: [500, 1300],
      mid: [1200, 4000],
      endgame: [600, 1800],
      deepChance: 0.12,
      deepRange: [4000, 7000],
      minDepthCap: 10,
      scramble: {
        under15: { range: [520, 1100], floor: 320 },
        under10: { range: [400, 850], floor: 300 },
        under4: { range: [280, 550], floor: 220 }
      }
    },
    rapid: {
      label: "Rapid",
      opening: [800, 2200],
      mid: [2500, 8000],
      endgame: [1000, 3500],
      deepChance: 0.18,
      deepRange: [8000, 15000],
      minDepthCap: 12,
      scramble: {
        under15: { range: [700, 1500], floor: 350 },
        under10: { range: [500, 1100], floor: 300 },
        under4: { range: [320, 650], floor: 240 }
      }
    },
    fast: {
      label: "Fast",
      opening: [100, 250],
      mid: [100, 250],
      endgame: [100, 250],
      deepChance: 0,
      deepRange: [150, 250],
      minDepthCap: 6
    }
  };
  const VALID_AUTO_MODES = new Set(["bullet", "blitz", "rapid", "fast", "custom"]);

  // Request correlation & Auto-Play state machine
  let analysisReqSeq = 0;
  let activeRequestId = null;
  let autoState = "OFF"; // OFF | WAITING_TURN | THINKING | DELAY | MOVING | VERIFYING | GAME_OVER | NEXT_GAME_WAIT | TRANSITIONING | RECONNECTING | PAUSED | STOPPED
  let autoStatusNote = "";
  let autoLastPlayedPosKey = "";
  let autoPendingMove = null;
  let autoDelayTimer = null;
  let autoVerifyTimer = null;
  let autoRetryCount = 0;
  let autoAttemptSeq = 0;

  // Auto Next Game state
  let gamesPlayedCount = 0;
  let gameCountedForCurrentGame = false;
  let nextGameTimer = null;
  let nextGameRetryTimer = null;
  let nextGameRetryCount = 0;
  let nextGameAttemptSeq = 0;
  let nextGameCountdownEnd = 0;

  let userPrefs = {
    enabled: true,
    showEvalBar: true,
    showBadge: true,
    quickMove: false,
    autoPlay: false,
    autoPlayPersistent: false,
    autoPlayMode: "blitz", // bullet | blitz | rapid | fast | custom
    autoPlayMinDelay: 600,
    autoPlayMaxDelay: 1800,
    autoPlayMinDepth: 10,
    autoPlayMaxCpLoss: 35,
    autoNextGame: false,
    autoNextType: "new", // new | rematch
    autoNextDelay: 3000,
    autoMaxGames: 5, // 0 = unlimited
    turnMode: "auto",
    theme: ""
  };

  function getPersistablePrefs() {
    if (userPrefs.autoPlayPersistent) {
      return { ...userPrefs };
    }
    const { autoPlay, ...rest } = userPrefs;
    return { ...rest, autoPlay: false };
  }

  function normalizeAutoMode(raw) {
    if (VALID_AUTO_MODES.has(raw)) return raw;
    if (raw === "human") return "rapid";
    if (raw === "balanced") return "blitz";
    return "blitz";
  }

  chrome.storage.local.get(
    [
      "enabled",
      "showEvalBar",
      "showBadge",
      "quickMove",
      "autoPlay",
      "autoPlayPersistent",
      "autoPlayMode",
      "autoPlayMinDelay",
      "autoPlayMaxDelay",
      "autoPlayMinDepth",
      "autoPlayMaxCpLoss",
      "autoNextGame",
      "autoNextType",
      "autoNextDelay",
      "autoMaxGames",
      "turnMode",
      "theme"
    ],
    (res) => {
      if (typeof res.enabled === "boolean") userPrefs.enabled = res.enabled;
      if (typeof res.showEvalBar === "boolean") userPrefs.showEvalBar = res.showEvalBar;
      if (typeof res.showBadge === "boolean") userPrefs.showBadge = res.showBadge;
      if (typeof res.quickMove === "boolean") userPrefs.quickMove = res.quickMove;
      if (typeof res.autoPlayPersistent === "boolean") userPrefs.autoPlayPersistent = res.autoPlayPersistent;
      if (res.autoPlayMode) userPrefs.autoPlayMode = normalizeAutoMode(res.autoPlayMode);
      if (typeof res.autoPlayMinDelay === "number" && Number.isFinite(res.autoPlayMinDelay)) {
        userPrefs.autoPlayMinDelay = Math.max(100, Math.min(10000, Math.round(res.autoPlayMinDelay)));
      }
      if (typeof res.autoPlayMaxDelay === "number" && Number.isFinite(res.autoPlayMaxDelay)) {
        userPrefs.autoPlayMaxDelay = Math.max(userPrefs.autoPlayMinDelay, Math.min(20000, Math.round(res.autoPlayMaxDelay)));
      }
      if (typeof res.autoPlayMinDepth === "number" && Number.isFinite(res.autoPlayMinDepth)) {
        userPrefs.autoPlayMinDepth = Math.max(1, Math.min(30, Math.round(res.autoPlayMinDepth)));
      }
      if (typeof res.autoPlayMaxCpLoss === "number" && Number.isFinite(res.autoPlayMaxCpLoss)) {
        userPrefs.autoPlayMaxCpLoss = Math.max(0, Math.min(300, Math.round(res.autoPlayMaxCpLoss)));
      }
      if (typeof res.autoNextGame === "boolean") userPrefs.autoNextGame = res.autoNextGame;
      if (res.autoNextType === "new" || res.autoNextType === "rematch") userPrefs.autoNextType = res.autoNextType;
      if (typeof res.autoNextDelay === "number" && Number.isFinite(res.autoNextDelay)) {
        userPrefs.autoNextDelay = Math.max(1000, Math.min(30000, Math.round(res.autoNextDelay)));
      }
      if (typeof res.autoMaxGames === "number" && Number.isFinite(res.autoMaxGames)) {
        userPrefs.autoMaxGames = Math.max(0, Math.min(10000, Math.round(res.autoMaxGames)));
      }
      if (res.turnMode) userPrefs.turnMode = res.turnMode;
      if (res.theme && THEME_PALETTES[res.theme]) userPrefs.theme = res.theme;

      // Restore Auto-Play automatically only when Persistent mode is explicitly enabled
      if (userPrefs.autoPlayPersistent && res.autoPlay === true) {
        userPrefs.autoPlay = true;
        setAutoState(isConnected ? "WAITING_TURN" : "RECONNECTING", "Persistent");
        showEngineToast("Auto-Play เปิดค้างอัตโนมัติ", `${userPrefs.autoPlayMode.toUpperCase()} · Esc หยุด`);
      }

      syncElementThemes();
      updateVisibilityStates();
    }
  );

  // ---------------------------------------------------------
  // Auto-Play State Machine, Realistic Timing & Auto Next Game
  // ---------------------------------------------------------
  function getPosKey(fen) {
    if (!fen || typeof fen !== "string") return "";
    const parts = fen.split(" ");
    return parts.length >= 2 ? `${parts[0]} ${parts[1]}` : parts[0];
  }

  function getPlayerColor() {
    if (userPrefs.turnMode === "w" || userPrefs.turnMode === "b") return userPrefs.turnMode;
    if (lastBridgePlayingAs === "w" || lastBridgePlayingAs === "b") return lastBridgePlayingAs;
    return lastBridgeFlipped ? "b" : "w";
  }

  function isMyTurn(rawFen) {
    if (!rawFen) return false;
    const parts = rawFen.split(" ");
    const turn = parts[1] || "w";
    return turn === getPlayerColor();
  }

  function getGamePhase(fen) {
    if (!fen || typeof fen !== "string") return "mid";
    const parts = fen.split(" ");
    const fullmove = parseInt(parts[5], 10) || 1;
    if (fullmove <= 8) return "opening";
    const placement = parts[0] || "";
    const pieceCount = (placement.match(/[pnbrqkPNBRQK]/g) || []).length;
    if (pieceCount <= 12) return "endgame";
    return "mid";
  }

  function sampleBell(min, max) {
    const lo = Math.min(min, max);
    const hi = Math.max(min, max);
    // Average of 3 uniforms => smooth bell-like cluster around the center
    const t = (Math.random() + Math.random() + Math.random()) / 3;
    return lo + t * (hi - lo);
  }

  function clearAutoTimers() {
    if (autoDelayTimer) {
      clearTimeout(autoDelayTimer);
      autoDelayTimer = null;
    }
    if (autoVerifyTimer) {
      clearTimeout(autoVerifyTimer);
      autoVerifyTimer = null;
    }
  }

  function clearNextGameTimers() {
    if (nextGameTimer) {
      clearTimeout(nextGameTimer);
      nextGameTimer = null;
    }
    if (nextGameRetryTimer) {
      clearTimeout(nextGameRetryTimer);
      nextGameRetryTimer = null;
    }
    nextGameCountdownEnd = 0;
  }

  function isSchedulerEnabled() {
    return !!serverState?.session_scheduler?.enabled;
  }

  function clearSessionEndRetryTimer() {
    if (sessionEndRetryTimer) {
      clearTimeout(sessionEndRetryTimer);
      sessionEndRetryTimer = null;
    }
    sessionEndRetryCount = 0;
  }

  function ensureSessionGameStarted() {
    if (!isSchedulerEnabled() || !ws || ws.readyState !== WebSocket.OPEN) return;
    if (lastBridgeGameOver) return;
    if (!currentSessionGameId) {
      currentSessionGameId = `g_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      sessionGameEndSentForId = "";
      console.log("[Chess Engine Studio] session_game_start:", currentSessionGameId);
      ws.send(
        JSON.stringify({
          type: "session_game_start",
          game_id: currentSessionGameId
        })
      );
    }
  }

  function sendSessionGameEnd(rawResult) {
    if (!isSchedulerEnabled() || !ws || ws.readyState !== WebSocket.OPEN) return;
    const norm = String(rawResult || "").toLowerCase();
    if (norm === "aborted") {
      clearSessionEndRetryTimer();
      sessionGameEndSentForId = currentSessionGameId || "__aborted__";
      console.log("[Chess Engine Studio] game aborted (not counted)");
      return;
    }
    if (!["win", "loss", "draw"].includes(norm)) return;
    if (!currentSessionGameId) {
      currentSessionGameId = `g_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    }
    if (sessionGameEndSentForId === currentSessionGameId) return;
    clearSessionEndRetryTimer();
    sessionGameEndSentForId = currentSessionGameId;
    console.log("[Chess Engine Studio] session_game_end:", currentSessionGameId, norm);
    ws.send(
      JSON.stringify({
        type: "session_game_end",
        game_id: currentSessionGameId,
        result: norm
      })
    );
  }

  function handleSessionGameOver(rawResult) {
    if (!isSchedulerEnabled()) return;
    const norm = String(rawResult || "").toLowerCase();
    if (norm === "aborted" || ["win", "loss", "draw"].includes(norm)) {
      sendSessionGameEnd(norm);
      return;
    }
    if (sessionGameEndSentForId && sessionGameEndSentForId === currentSessionGameId) return;
    if (sessionEndRetryTimer || sessionEndRetryCount >= 12) return;
    // Keep retrying while the game-over modal finishes rendering on Chess.com
    sessionEndRetryCount += 1;
    sessionEndRetryTimer = setTimeout(() => {
      sessionEndRetryTimer = null;
      if (!lastBridgeGameOver) return;
      if (sessionGameEndSentForId && sessionGameEndSentForId === currentSessionGameId) return;
      requestBridgeScan(true);
    }, 600);
  }

  let extStatePushTimer = null;

  function pushExtStateToServer(immediate = false) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const sendNow = () => {
      extStatePushTimer = null;
      if (!ws || ws.readyState !== WebSocket.OPEN) return;
      ws.send(
        JSON.stringify({
          type: "ext_state",
          state: {
            boardStatus,
            prefs: userPrefs,
            lines: currentLines.slice(0, 3),
            autoState,
            autoStatusNote,
            gamesPlayedCount,
            clockSec: lastBridgeClockSec,
            gameOver: lastBridgeGameOver
          }
        })
      );
    };
    if (immediate) {
      if (extStatePushTimer) clearTimeout(extStatePushTimer);
      sendNow();
      return;
    }
    if (extStatePushTimer) return;
    extStatePushTimer = setTimeout(sendNow, 180);
  }

  function applyPrefsUpdate(incoming, sourceLabel = "Popup") {
    const { autoPlay: incomingAutoPlay, ...restPrefs } = incoming || {};
    const prevNext = userPrefs.autoNextGame;
    const prevMaxGames = userPrefs.autoMaxGames;
    Object.assign(userPrefs, restPrefs);
    if (typeof userPrefs.autoMaxGames === "number" && Number.isFinite(userPrefs.autoMaxGames)) {
      userPrefs.autoMaxGames = Math.max(0, Math.min(10000, Math.round(userPrefs.autoMaxGames)));
    }
    if (userPrefs.autoPlayMode) {
      userPrefs.autoPlayMode = normalizeAutoMode(userPrefs.autoPlayMode);
    }
    if (!prevNext && userPrefs.autoNextGame) {
      gamesPlayedCount = 0;
      nextGameRetryCount = 0;
      if (lastBridgeGameOver && userPrefs.autoPlay) {
        handleGameOverTransition("Game Over");
      }
    }
    // Two-way sync: when Auto Next max games is updated to a positive value, sync scheduler total_games
    if (
      "autoMaxGames" in restPrefs &&
      userPrefs.autoMaxGames > 0 &&
      userPrefs.autoMaxGames !== prevMaxGames &&
      ws &&
      ws.readyState === WebSocket.OPEN &&
      serverState?.session_scheduler?.total_games !== userPrefs.autoMaxGames
    ) {
      ws.send(
        JSON.stringify({
          type: "update_session_scheduler",
          scheduler: { total_games: userPrefs.autoMaxGames }
        })
      );
    }
    if (typeof incomingAutoPlay === "boolean" && incomingAutoPlay !== userPrefs.autoPlay) {
      setAutoPlayEnabled(incomingAutoPlay, sourceLabel);
    }
    chrome.storage.local.set(getPersistablePrefs());
    syncElementThemes();
    updateVisibilityStates();
    if (!userPrefs.enabled) {
      clearOverlay();
    } else {
      renderOverlay(currentLines);
    }
    if (userPrefs.showEvalBar) {
      renderEvalBar(currentLines);
    }
    if (userPrefs.showBadge || userPrefs.autoPlay) {
      const activeEng = serverState?.engines?.find((e) => e.id === serverState.active_engine_id);
      renderBadge(currentLines, activeEng);
    }
    if (userPrefs.enabled || userPrefs.showEvalBar || userPrefs.showBadge || userPrefs.autoPlay) {
      requestBridgeScan(true);
    }
    pushExtStateToServer(true);
  }

  function setAutoState(nextState, note = "") {
    autoState = nextState;
    autoStatusNote = note;
    refreshBadgeState();
    pushExtStateToServer(false);
  }

  function refreshBadgeState() {
    const activeEng = serverState?.engines?.find((e) => e.id === serverState.active_engine_id);
    renderBadge(currentLines, activeEng);
  }

  function setAutoPlayEnabled(enabled, sourceLabel = "") {
    if (enabled) {
      if (!isConnected && !userPrefs.autoPlayPersistent) {
        showEngineToast("เปิด Auto-Play ไม่ได้ (Offline)", "ไม่มีการเชื่อมต่อ");
        return false;
      }
      if (lastBridgeGameOver && !userPrefs.autoPlayPersistent && !userPrefs.autoNextGame) {
        showEngineToast("เปิด Auto-Play ไม่ได้ (จบเกมแล้ว)", "Game Over");
        return false;
      }
      clearAutoTimers();
      clearNextGameTimers();
      userPrefs.autoPlay = true;
      autoLastPlayedPosKey = "";
      autoPendingMove = null;
      autoRetryCount = 0;
      nextGameRetryCount = 0;
      if (userPrefs.autoNextGame) {
        gamesPlayedCount = 0;
      }
      chrome.storage.local.set(getPersistablePrefs());

      if (!isConnected) {
        setAutoState("RECONNECTING", "Offline");
      } else if (lastBridgeGameOver) {
        handleGameOverTransition("Game Over");
      } else {
        setAutoState("WAITING_TURN", "");
      }
      const modeLabel = (TIME_PROFILES[userPrefs.autoPlayMode]?.label || userPrefs.autoPlayMode).toUpperCase();
      const chip = [modeLabel, sourceLabel || "Esc หยุด"].join(" · ");
      showEngineToast("เปิด Auto-Play", chip);
      requestBridgeScan(true);
      return true;
    }
    stopAutoPlay("ปิด Auto-Play", sourceLabel, "OFF", true);
    return true;
  }

  function stopAutoPlay(toastTitle = "หยุด Auto-Play", chipText = "", nextState = "STOPPED", persistOff = true) {
    const wasOn = userPrefs.autoPlay;
    clearAutoTimers();
    clearNextGameTimers();
    userPrefs.autoPlay = false;
    autoPendingMove = null;
    autoRetryCount = 0;
    nextGameRetryCount = 0;
    if (persistOff) {
      chrome.storage.local.set(getPersistablePrefs());
    }
    setAutoState(nextState, toastTitle);
    if (wasOn || nextState === "STOPPED") {
      showEngineToast(toastTitle, chipText);
    }
  }

  function handleGameOverTransition(reason = "Game Over") {
    clearAutoTimers();
    autoPendingMove = null;
    autoRetryCount = 0;

    if (!gameCountedForCurrentGame) {
      gameCountedForCurrentGame = true;
      gamesPlayedCount += 1;
    }

    if (userPrefs.autoNextGame) {
      const limit = userPrefs.autoMaxGames || 0;
      if (limit > 0 && gamesPlayedCount >= limit) {
        userPrefs.autoNextGame = false;
        chrome.storage.local.set(getPersistablePrefs());
        if (userPrefs.autoPlayPersistent) {
          setAutoState("GAME_OVER", `ครบ ${gamesPlayedCount}/${limit} เกม`);
          showEngineToast(`ครบโควตา ${gamesPlayedCount}/${limit} เกม`, "หยุด Auto Next");
        } else {
          stopAutoPlay(`ครบโควตา ${gamesPlayedCount}/${limit} เกม`, "Done", "STOPPED", true);
        }
        return;
      }

      const delayMs = Math.max(1000, userPrefs.autoNextDelay || 3000);
      nextGameCountdownEnd = Date.now() + delayMs;
      setAutoState("NEXT_GAME_WAIT", `${(delayMs / 1000).toFixed(1)}s`);
      showEngineToast(
        `จบเกมแล้ว · เริ่มเกมต่อไปใน ${(delayMs / 1000).toFixed(1)}s`,
        limit > 0 ? `G${gamesPlayedCount}/${limit}` : `G${gamesPlayedCount}`
      );
      if (nextGameTimer) clearTimeout(nextGameTimer);
      nextGameTimer = setTimeout(() => {
        nextGameTimer = null;
        triggerNextGameClick();
      }, delayMs);
      return;
    }

    if (userPrefs.autoPlayPersistent) {
      setAutoState("GAME_OVER", "รอเกมใหม่");
      showEngineToast("จบเกมแล้ว (เปิดค้างรอเกมใหม่)", reason);
    } else {
      stopAutoPlay("หยุด Auto-Play (จบเกมแล้ว)", reason, "STOPPED", true);
    }
  }

  function triggerNextGameClick() {
    if (!userPrefs.autoPlay || !userPrefs.autoNextGame) return;
    if (!lastBridgeGameOver && autoState !== "NEXT_GAME_WAIT") return;
    const attemptId = ++nextGameAttemptSeq;
    setAutoState("TRANSITIONING", userPrefs.autoNextType === "rematch" ? "Rematch" : "New Game");
    window.postMessage(
      {
        source: "CHESS_ENGINE_NEXT_GAME",
        preference: userPrefs.autoNextType || "new",
        attemptId
      },
      "*"
    );

    if (nextGameRetryTimer) clearTimeout(nextGameRetryTimer);
    nextGameRetryTimer = setTimeout(() => {
      nextGameRetryTimer = null;
      if (!userPrefs.autoPlay || !userPrefs.autoNextGame) return;
      if (!lastBridgeGameOver) return;
      if (nextGameRetryCount < 1) {
        nextGameRetryCount += 1;
        setAutoState("NEXT_GAME_WAIT", `Retry ${nextGameRetryCount}/1`);
        showEngineToast("ลองกดเริ่มเกมใหม่อีกครั้ง...", userPrefs.autoNextType);
        triggerNextGameClick();
      } else {
        nextGameRetryCount = 0;
        if (userPrefs.autoPlayPersistent) {
          setAutoState("GAME_OVER", "ไม่พบปุ่มเกมใหม่");
        } else {
          stopAutoPlay("หยุด Auto-Play (กดเกมใหม่ไม่สำเร็จ)", "Button", "STOPPED", true);
        }
      }
    }, 5500);
  }

  function chooseAutoMove(lines, turn) {
    const valid = (lines || []).filter((l) => l && typeof l.move === "string" && l.move.length >= 4);
    if (valid.length === 0) return null;

    const top = valid.find((l) => l.rank === 1) || valid[0];
    const mode = userPrefs.autoPlayMode;
    const maxLoss = Math.max(0, userPrefs.autoPlayMaxCpLoss || 0);
    if (mode === "fast" || maxLoss <= 0 || valid.length < 2 || top.score_type === "mate") {
      return top;
    }

    const sign = turn === "b" ? -1 : 1;
    const topPov = (top.score || 0) * sign;

    const candidates = valid.filter((l) => {
      if (l.score_type === "mate") return false;
      const pov = (l.score || 0) * sign;
      return topPov - pov <= maxLoss;
    });

    if (candidates.length <= 1) return top;

    const weights = candidates.map((l) => {
      const diff = Math.max(0, topPov - (l.score || 0) * sign);
      return 1 / (1 + diff / 18);
    });
    const total = weights.reduce((a, b) => a + b, 0);
    let r = Math.random() * total;
    for (let i = 0; i < candidates.length; i++) {
      r -= weights[i];
      if (r <= 0) return candidates[i];
    }
    return candidates[0];
  }

  function computeAutoDelayMs(lines, turn, fen) {
    const mode = userPrefs.autoPlayMode;
    if (mode === "fast") {
      return Math.round(sampleBell(100, 250));
    }

    const profile = TIME_PROFILES[mode];
    const phase = getGamePhase(fen);
    let delay;
    let maxCap;

    if (profile) {
      const [lo, hi] = profile[phase] || profile.mid;
      delay = sampleBell(lo, hi);
      maxCap = profile.deepRange[1];

      // Occasional natural "deep think" pause in middlegame/endgame when not forced mate & clock is healthy
      const top = lines?.[0];
      const clockHealthy = lastBridgeClockSec === null || lastBridgeClockSec > 35;
      if (
        clockHealthy &&
        phase !== "opening" &&
        top?.score_type !== "mate" &&
        Math.random() < profile.deepChance
      ) {
        delay = sampleBell(profile.deepRange[0], profile.deepRange[1]);
      }
    } else {
      const minD = Math.max(100, userPrefs.autoPlayMinDelay || 600);
      const maxD = Math.max(minD, userPrefs.autoPlayMaxDelay || 1800);
      delay = sampleBell(minD, maxD);
      maxCap = maxD * 1.4;
    }

    // Complexity multiplier from top 2 lines
    let isSimpleMove = false;
    let isComplexMove = false;
    if (lines && lines.length > 0) {
      const top = lines[0];
      const second = lines[1];
      if (top.score_type === "mate") {
        delay *= 0.6;
        isSimpleMove = true;
      } else if (second && second.score_type !== "mate") {
        const sign = turn === "b" ? -1 : 1;
        const gap = Math.abs((top.score - second.score) * sign);
        if (gap >= 250) {
          delay *= 0.65;
          isSimpleMove = true;
        } else if (gap <= 35) {
          delay *= 1.35;
          isComplexMove = true;
        }
      }
    }

    // Clock-aware time scramble protection (gradual, per-mode, human-paced)
    let floorMs = profile?.minFloorMs || 280;
    if (lastBridgeClockSec !== null && Number.isFinite(lastBridgeClockSec)) {
      const minD = Math.max(100, userPrefs.autoPlayMinDelay || 600);
      const maxD = Math.max(minD, userPrefs.autoPlayMaxDelay || 1800);
      const sc = profile?.scramble || {
        under15: {
          range: [Math.max(320, minD * 0.5), Math.max(700, maxD * 0.45)],
          floor: 300
        },
        under10: {
          range: [Math.max(300, minD * 0.4), Math.max(650, maxD * 0.35)],
          floor: 280
        },
        under4: {
          range: [Math.max(220, minD * 0.3), Math.max(450, maxD * 0.25)],
          floor: 200
        }
      };

      const applyScramble = (tier, complexCapMult = 1.25) => {
        let sDelay = sampleBell(tier.range[0], tier.range[1]);
        if (isSimpleMove) {
          sDelay *= 0.8;
        } else if (isComplexMove) {
          sDelay *= complexCapMult;
        }
        delay = Math.min(delay, sDelay);
        floorMs = tier.floor;
      };

      if (lastBridgeClockSec < 4) {
        applyScramble(sc.under4, 1.15);
      } else if (lastBridgeClockSec < 10) {
        applyScramble(sc.under10, 1.25);
      } else if (lastBridgeClockSec < 15) {
        applyScramble(sc.under15, 1.25);
      } else if (lastBridgeClockSec < 25) {
        delay = Math.min(delay * 0.55, 1600);
        floorMs = Math.max(floorMs, 280);
      } else if (lastBridgeClockSec < 60) {
        delay *= 0.75;
      }
    }

    return Math.round(Math.max(floorMs, Math.min(maxCap, delay)));
  }

  function evaluateAutoPlayCandidate(msg) {
    if (!userPrefs.autoPlay) return;
    if (document.hidden) {
      if (userPrefs.autoPlayPersistent) {
        clearAutoTimers();
        autoPendingMove = null;
        setAutoState("PAUSED", "Tab hidden");
      } else {
        stopAutoPlay("หยุด Auto-Play (สลับแท็บ)", "Safety", "STOPPED", true);
      }
      return;
    }
    if (!isConnected || lastBridgeGameOver) return;
    if (!lastRawFen || !isMyTurn(lastRawFen)) {
      clearAutoTimers();
      autoPendingMove = null;
      setAutoState("WAITING_TURN");
      return;
    }

    const curPosKey = getPosKey(lastRawFen);
    const anaPosKey = getPosKey(msg.fen || "");
    if (!curPosKey || curPosKey !== anaPosKey) return;
    if (curPosKey === autoLastPlayedPosKey) return;
    if (autoState === "MOVING" || autoState === "VERIFYING") return;

    // Engine returned bestmove (none) => likely checkmate/stalemate
    if (msg.final && (!msg.bestmove || msg.bestmove === "(none)")) {
      lastBridgeGameOver = true;
      handleGameOverTransition("No legal moves");
      return;
    }

    const lines = msg.lines || [];
    const topDepth = lines[0]?.depth || 0;
    const profileCap = TIME_PROFILES[userPrefs.autoPlayMode]?.minDepthCap;
    const targetDepth =
      userPrefs.autoPlayMode === "fast" || userPrefs.autoPlayMode === "bullet"
        ? Math.min(profileCap || 6, userPrefs.autoPlayMinDepth)
        : userPrefs.autoPlayMinDepth;
    const lowTime = lastBridgeClockSec !== null && lastBridgeClockSec < 12;
    const ready = !!msg.final || topDepth >= targetDepth || (lowTime && topDepth >= 4);

    if (!ready) {
      if (autoState !== "THINKING") setAutoState("THINKING", `d${topDepth}/${targetDepth}`);
      return;
    }

    // If a move is already scheduled for this exact position, don't reschedule on deeper updates
    if (autoState === "DELAY" && autoPendingMove && autoPendingMove.posKey === curPosKey) {
      return;
    }

    const turn = lastRawFen.split(" ")[1] || "w";
    const chosen = chooseAutoMove(lines, turn);
    const chosenMove = chosen?.move || msg.bestmove;
    if (!chosenMove || chosenMove.length < 4) return;

    const chosenRank = chosen?.rank || 1;
    const delayMs = computeAutoDelayMs(lines, turn, lastRawFen);
    autoPendingMove = {
      move: chosenMove,
      posKey: curPosKey,
      fenBefore: lastRawFen,
      rank: chosenRank,
      delayMs
    };
    setAutoState("DELAY", `${chosenMove} · ${(delayMs / 1000).toFixed(1)}s`);

    if (autoDelayTimer) clearTimeout(autoDelayTimer);
    autoDelayTimer = setTimeout(() => {
      autoDelayTimer = null;
      dispatchAutoMove();
    }, delayMs);
  }

  function dispatchAutoMove() {
    if (!userPrefs.autoPlay || !autoPendingMove) return;
    if (document.hidden) {
      if (userPrefs.autoPlayPersistent) {
        autoPendingMove = null;
        setAutoState("PAUSED", "Tab hidden");
      } else {
        stopAutoPlay("หยุด Auto-Play (สลับแท็บ)", "Safety", "STOPPED", true);
      }
      return;
    }
    if (lastBridgeGameOver) {
      handleGameOverTransition("Game Over");
      return;
    }
    const curPosKey = getPosKey(lastRawFen);
    if (!curPosKey || curPosKey !== autoPendingMove.posKey || !isMyTurn(lastRawFen)) {
      autoPendingMove = null;
      setAutoState("WAITING_TURN");
      return;
    }

    const attemptId = ++autoAttemptSeq;
    autoPendingMove.attemptId = attemptId;
    setAutoState("MOVING", autoPendingMove.move);

    window.postMessage(
      {
        source: "CHESS_ENGINE_DO_MOVE",
        move: autoPendingMove.move,
        rank: autoPendingMove.rank,
        meta: {
          attemptId,
          source: "auto",
          fenBefore: autoPendingMove.fenBefore
        }
      },
      "*"
    );

    if (autoVerifyTimer) clearTimeout(autoVerifyTimer);
    autoVerifyTimer = setTimeout(() => {
      autoVerifyTimer = null;
      if (!userPrefs.autoPlay || !autoPendingMove || autoPendingMove.attemptId !== attemptId) return;
      handleAutoMoveOutcome(false, "Verify timeout");
    }, 1200);
  }

  function handleAutoMoveOutcome(ok, errMsg = "") {
    if (autoVerifyTimer) {
      clearTimeout(autoVerifyTimer);
      autoVerifyTimer = null;
    }
    if (!userPrefs.autoPlay || !autoPendingMove) return;

    if (ok) {
      autoLastPlayedPosKey = autoPendingMove.posKey;
      autoPendingMove = null;
      autoRetryCount = 0;
      setAutoState("WAITING_TURN");
      return;
    }

    if (autoRetryCount < 1) {
      autoRetryCount++;
      setAutoState("VERIFYING", `Retry ${autoRetryCount}/1`);
      showEngineToast("ลองเดินซ้ำอีกครั้ง...", autoPendingMove.move);
      if (autoDelayTimer) clearTimeout(autoDelayTimer);
      autoDelayTimer = setTimeout(() => {
        autoDelayTimer = null;
        dispatchAutoMove();
      }, 300);
      return;
    }

    const failedMove = autoPendingMove.move;
    stopAutoPlay(`หยุด Auto-Play: เดินไม่สำเร็จ (${failedMove})`, errMsg || "Retry failed", "STOPPED", true);
  }

  document.addEventListener("visibilitychange", () => {
    if (!userPrefs.autoPlay) return;
    if (document.hidden) {
      if (userPrefs.autoPlayPersistent) {
        clearAutoTimers();
        autoPendingMove = null;
        setAutoState("PAUSED", "Tab hidden");
      } else {
        stopAutoPlay("หยุด Auto-Play (สลับแท็บ)", "Safety", "STOPPED", true);
      }
    } else if (userPrefs.autoPlayPersistent && autoState === "PAUSED") {
      setAutoState(lastBridgeGameOver ? "GAME_OVER" : "WAITING_TURN", "");
      requestBridgeScan(true);
    }
  });

  // ---------------------------------------------------------
  // WebSocket Connection
  // ---------------------------------------------------------
  function connectWS() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    try {
      ws = new WebSocket(WS_URL);
    } catch (e) {
      scheduleReconnect();
      return;
    }

    ws.onopen = () => {
      isConnected = true;
      if (userPrefs.autoPlay && autoState === "RECONNECTING") {
        setAutoState(lastBridgeGameOver ? "GAME_OVER" : "WAITING_TURN", "");
      }
      ws.send(JSON.stringify({ type: "get_state" }));
      pushExtStateToServer(true);
      lastSentFen = "";
      requestBridgeScan(true);
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "state") {
          serverState = msg;
          if (msg.settings?.theme && THEME_PALETTES[msg.settings.theme]) {
            userPrefs.theme = msg.settings.theme;
            chrome.storage.local.set({ theme: msg.settings.theme });
          }
          // Two-way sync: mirror scheduler total_games into Auto Next max games
          const schedTotal = msg.session_scheduler?.total_games;
          if (
            typeof schedTotal === "number" &&
            Number.isFinite(schedTotal) &&
            schedTotal > 0 &&
            schedTotal <= 10000 &&
            schedTotal !== userPrefs.autoMaxGames
          ) {
            userPrefs.autoMaxGames = Math.round(schedTotal);
            chrome.storage.local.set(getPersistablePrefs());
            refreshBadgeState();
            pushExtStateToServer(false);
          }
          if (msg.session_scheduler?.enabled && lastRawFen && !lastBridgeGameOver && !currentSessionGameId) {
            ensureSessionGameStarted();
          }
          syncElementThemes();
          if (currentLines.length > 0) {
            renderOverlay(currentLines);
            renderEvalBar(currentLines);
            renderBadge(currentLines, msg.engines?.find((e) => e.id === msg.active_engine_id));
          }
          lastSentFen = "";
          requestBridgeScan(true);
        } else if (msg.type === "engine_switched") {
          const engName = msg.engine?.name || "Engine";
          const prefix = msg.changed === false ? "ใช้งานอยู่:" : "สลับเอนจิน →";
          const chipParts = [];
          if (msg.slot) chipParts.push(`Slot ${msg.slot}`);
          if (msg.key) chipParts.push(msg.key);
          if (msg.engine?.elo) chipParts.push(`ELO ${msg.engine.elo}`);
          showEngineToast(`${prefix} ${engName}`, chipParts.join(" · "));
        } else if (msg.type === "force_rescan") {
          lastSentFen = "";
          requestBridgeScan(true);
        } else if (msg.type === "remote_command") {
          const cmd = msg.command || {};
          if (cmd.type === "update_prefs" && cmd.prefs) {
            applyPrefsUpdate(cmd.prefs, "Remote");
          } else if (cmd.type === "set_auto_play") {
            setAutoPlayEnabled(!!cmd.enabled, "Remote");
            pushExtStateToServer(true);
          } else if (cmd.type === "stop_auto_play") {
            stopAutoPlay("หยุด Auto-Play จากมือถือ", "Remote", "STOPPED", true);
            pushExtStateToServer(true);
          } else if (cmd.type === "force_analyze") {
            requestBridgeScan(true);
            pushExtStateToServer(true);
          }
        } else if (msg.type === "analysis") {
          // Ignore stale analysis responses belonging to an earlier request_id
          if (msg.request_id && activeRequestId && msg.request_id !== activeRequestId) {
            return;
          }
          currentLines = msg.lines || [];
          lastAnalysisFen = msg.fen || lastSentFen;
          renderOverlay(currentLines);
          renderEvalBar(currentLines);
          renderBadge(currentLines, msg.engine);
          evaluateAutoPlayCandidate(msg);
          pushExtStateToServer(false);
        }
      } catch (e) {
        console.error("[Chess Engine Studio] WS message error:", e);
      }
    };

    ws.onclose = () => {
      isConnected = false;
      if (userPrefs.autoPlay) {
        if (userPrefs.autoPlayPersistent) {
          clearAutoTimers();
          autoPendingMove = null;
          setAutoState("RECONNECTING", "Offline");
        } else {
          stopAutoPlay("หยุด Auto-Play (หลุดการเชื่อมต่อ)", "Offline", "STOPPED", true);
        }
      }
      scheduleReconnect();
    };

    ws.onerror = () => {
      isConnected = false;
    };
  }

  function scheduleReconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer);
    reconnectTimer = setTimeout(connectWS, 2500);
  }

  // ---------------------------------------------------------
  // Receive FEN from MAIN World Bridge
  // ---------------------------------------------------------
  function applyTurnOverride(fen) {
    if (!fen) return null;
    const parts = fen.split(" ");
    if (parts.length < 2) return fen;
    if (userPrefs.turnMode === "w" || userPrefs.turnMode === "b") {
      parts[1] = userPrefs.turnMode;
    }
    return parts.join(" ");
  }

  function submitFenIfNeeded(rawFen, force = false) {
    if (!userPrefs.enabled && !userPrefs.showEvalBar && !userPrefs.showBadge && !userPrefs.autoPlay) {
      clearOverlay();
      return;
    }
    if (!rawFen) return;
    lastRawFen = rawFen;
    const effectiveFen = applyTurnOverride(rawFen);
    const posKey = getPosKey(rawFen);

    if (userPrefs.autoPlay) {
      // Cancel pending move if board position changed underneath us
      if (autoPendingMove && posKey !== autoPendingMove.posKey) {
        clearAutoTimers();
        autoPendingMove = null;
        autoRetryCount = 0;
      }
      if (!isMyTurn(rawFen)) {
        setAutoState("WAITING_TURN");
      } else if (posKey !== autoLastPlayedPosKey && autoState !== "MOVING" && autoState !== "VERIFYING") {
        setAutoState("THINKING");
      }
    }

    if (!force && effectiveFen === lastSentFen) return;

    lastSentFen = effectiveFen;
    const reqId = `r${++analysisReqSeq}`;
    activeRequestId = reqId;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "analyze", fen: effectiveFen, request_id: reqId }));
    }
  }

  function requestBridgeScan(force = false) {
    if (force) lastSentFen = "";
    window.postMessage({ source: "CHESS_ENGINE_REQUEST_SCAN" }, "*");
    if (lastRawFen && force) {
      submitFenIfNeeded(lastRawFen, true);
    }
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    if (event.data?.source === "CHESS_ENGINE_MOVE_RESULT") {
      const { ok, move, rank, error, moveSource, attemptId, verified } = event.data;
      if (moveSource === "auto") {
        if (autoPendingMove && attemptId === autoPendingMove.attemptId) {
          handleAutoMoveOutcome(!!(ok && verified !== false), error || "Unchanged");
        }
        return;
      }
      if (ok) {
        showEngineToast(`เดินตา #${rank}: ${move}`, `Quick Move`);
      } else {
        showEngineToast(`เดินตาไม่สำเร็จ (${move || "-"})`, error || "Error");
      }
      return;
    }
    if (event.data?.source === "CHESS_ENGINE_NEXT_GAME_RESULT") {
      const { ok, label, error } = event.data;
      if (ok) {
        showEngineToast(`กดเริ่มเกมใหม่: ${label || "OK"}`, "Auto Next");
      } else {
        showEngineToast("ไม่พบปุ่มเริ่มเกมใหม่", error || "Retrying...");
      }
      return;
    }
    if (event.data?.source !== "CHESS_ENGINE_BRIDGE") {
      return;
    }
    const { fen, flipped, playingAs, gameOver, gameResult, gameUrl, clockSec, status } = event.data;
    if (typeof playingAs === "string" && (playingAs === "w" || playingAs === "b")) {
      lastBridgePlayingAs = playingAs;
    }
    if (typeof clockSec === "number" && Number.isFinite(clockSec)) {
      lastBridgeClockSec = clockSec;
    } else if (clockSec === null) {
      lastBridgeClockSec = null;
    }
    if (typeof gameResult === "string") {
      lastBridgeGameResult = gameResult;
    } else if (gameResult === null) {
      lastBridgeGameResult = null;
    }
    // Detect URL navigation or fullmove reset (e.g. clicking New Game/Rematch directly)
    const curFullmove = fen ? parseInt(fen.split(" ")[5] || "1", 10) || 1 : 0;
    const urlChanged = !!(gameUrl && lastBridgeGameUrl && gameUrl !== lastBridgeGameUrl);
    const moveReset = !!(curFullmove === 1 && lastBridgeFullmove >= 3 && !gameOver);
    if (gameUrl) lastBridgeGameUrl = gameUrl;
    if (curFullmove > 0) lastBridgeFullmove = curFullmove;

    if ((urlChanged || moveReset) && !gameOver) {
      clearNextGameTimers();
      clearSessionEndRetryTimer();
      currentSessionGameId = "";
      sessionGameEndSentForId = "";
      gameCountedForCurrentGame = false;
      nextGameRetryCount = 0;
      autoLastPlayedPosKey = "";
      autoPendingMove = null;
      autoRetryCount = 0;
      ensureSessionGameStarted();
    }

    if (typeof gameOver === "boolean") {
      const wasGameOver = lastBridgeGameOver;
      lastBridgeGameOver = gameOver;
      if (gameOver && !wasGameOver) {
        handleSessionGameOver(gameResult);
        if (userPrefs.autoPlay) {
          handleGameOverTransition("Game Over");
        }
      } else if (gameOver && wasGameOver) {
        handleSessionGameOver(gameResult);
      } else if (!gameOver && wasGameOver) {
        // Fresh game started — reset per-game guards and resume automatically
        clearNextGameTimers();
        clearSessionEndRetryTimer();
        currentSessionGameId = "";
        sessionGameEndSentForId = "";
        ensureSessionGameStarted();
        gameCountedForCurrentGame = false;
        nextGameRetryCount = 0;
        autoLastPlayedPosKey = "";
        autoPendingMove = null;
        autoRetryCount = 0;
        if (userPrefs.autoPlay) {
          setAutoState("WAITING_TURN", "");
          showEngineToast("เริ่มเกมใหม่แล้ว · Auto-Play พร้อมทำงาน", userPrefs.autoPlayMode.toUpperCase());
        }
      }
    }
    if (fen && !gameOver && isSchedulerEnabled() && !currentSessionGameId) {
      ensureSessionGameStarted();
    }
    if (!fen && userPrefs.autoPlay) {
      if (userPrefs.autoPlayPersistent) {
        clearAutoTimers();
        autoPendingMove = null;
        setAutoState("TRANSITIONING", "No board");
      } else {
        stopAutoPlay("หยุด Auto-Play (ไม่พบกระดาน)", "No Board", "STOPPED", true);
      }
    }
    if (status) {
      if (fen && !gameOver && (userPrefs.turnMode === "w" || userPrefs.turnMode === "b")) {
        boardStatus = `อ่านกระดานสำเร็จ (บังคับตา${userPrefs.turnMode === "w" ? "ขาว" : "ดำ"})`;
      } else {
        boardStatus = status;
      }
    }
    if (typeof flipped === "boolean" && flipped !== lastBridgeFlipped) {
      lastBridgeFlipped = flipped;
      if (currentLines.length > 0) {
        renderOverlay(currentLines);
        renderEvalBar(currentLines);
      }
    }
    if (fen) {
      submitFenIfNeeded(fen, false);
    }
  });

  // ---------------------------------------------------------
  // Cached Pixel-Exact 8x8 Grid Finder (Zero Polling Overhead)
  // ---------------------------------------------------------
  function getExactBoardElement() {
    if (cachedBoardEl && cachedBoardEl.isConnected) {
      const r = cachedBoardEl.getBoundingClientRect();
      if (r.width >= 180 && r.height >= 180) {
        return cachedBoardEl;
      }
    }

    const primary = document.querySelectorAll("wc-chess-board, chess-board");
    for (const el of primary) {
      const r = el.getBoundingClientRect();
      if (r.width >= 180 && r.height >= 180) {
        cachedBoardEl = el;
        attachResizeObserver(el);
        return el;
      }
    }

    const fallback = Array.from(document.querySelectorAll(".board")).filter((el) => {
      const id = (el.id || "").toLowerCase();
      if (id.includes("layout")) return false;
      const r = el.getBoundingClientRect();
      return r.width >= 180 && r.height >= 180 && Math.abs(r.width - r.height) <= 8;
    });

    if (fallback[0]) {
      cachedBoardEl = fallback[0];
      attachResizeObserver(fallback[0]);
      return fallback[0];
    }
    return null;
  }

  function attachResizeObserver(el) {
    if (resizeObserver) resizeObserver.disconnect();
    resizeObserver = new ResizeObserver(() => scheduleSyncPosition());
    resizeObserver.observe(el);
  }

  function getExactGridRect(board) {
    if (!board) return null;
    const inner =
      board.shadowRoot?.querySelector(".board, svg.coordinates, svg.arrows") ||
      board.querySelector("svg.coordinates, svg.arrows");
    if (inner) {
      const ir = inner.getBoundingClientRect();
      if (ir.width >= 180 && ir.height >= 180 && Math.abs(ir.width - ir.height) <= 6) {
        return ir;
      }
    }
    const r = board.getBoundingClientRect();
    const size = Math.min(r.width, r.height);
    const left = r.left + (r.width - size) / 2;
    const top = r.top + (r.height - size) / 2;
    return { left, top, width: size, height: size };
  }

  function isBoardFlipped(board) {
    if (lastBridgeFlipped) return true;
    if (!board) return false;
    return (
      board.classList?.contains("flipped") ||
      board.getAttribute?.("flipped") === "true"
    );
  }

  // ---------------------------------------------------------
  // Sync Overlay & Side Evaluation Bar Geometry
  // ---------------------------------------------------------
  function ensureHologramSvg() {
    let host = document.getElementById("chess-engine-hologram-host");
    if (!host) {
      host = document.createElement("div");
      host.id = "chess-engine-hologram-host";
      document.body.appendChild(host);
    }

    let svg = document.getElementById("chess-engine-overlay-svg");
    if (!svg) {
      svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("id", "chess-engine-overlay-svg");
      svg.setAttribute("viewBox", "0 0 800 800");
      svg.setAttribute("preserveAspectRatio", "none");
      host.appendChild(svg);
    }
    return { host, svg };
  }

  function ensureEvalBar() {
    let bar = document.getElementById("chess-engine-eval-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "chess-engine-eval-bar";
      bar.innerHTML = `
        <div class="eval-fill"></div>
        <div class="eval-midline"></div>
        <div class="eval-top-txt"></div>
        <div class="eval-bot-txt">0.0</div>
      `;
      document.body.appendChild(bar);
    }
    return bar;
  }

  function syncOverlayPosition() {
    syncScheduled = false;
    const board = getExactBoardElement();
    const rect = getExactGridRect(board);

    const host = document.getElementById("chess-engine-hologram-host");
    if (host) {
      if (!rect || !userPrefs.enabled) {
        host.style.display = "none";
      } else {
        host.style.display = "block";
        host.style.left = `${rect.left}px`;
        host.style.top = `${rect.top}px`;
        host.style.width = `${rect.width}px`;
        host.style.height = `${rect.height}px`;
      }
    }

    const bar = document.getElementById("chess-engine-eval-bar");
    if (bar) {
      if (!rect || !userPrefs.showEvalBar) {
        bar.style.display = "none";
      } else {
        bar.style.display = "flex";
        const barW = 24;
        const gap = 6;
        // Place cleanly to the left of the board; if tight on left edge, place to the right
        let barLeft = rect.left - barW - gap;
        if (barLeft < 4) {
          barLeft = rect.left + rect.width + gap;
        }
        bar.style.left = `${barLeft}px`;
        bar.style.top = `${rect.top}px`;
        bar.style.height = `${rect.height}px`;
      }
    }
  }

  function scheduleSyncPosition() {
    if (syncScheduled) return;
    syncScheduled = true;
    requestAnimationFrame(syncOverlayPosition);
  }

  window.addEventListener("resize", scheduleSyncPosition, { passive: true });
  window.addEventListener("scroll", scheduleSyncPosition, { passive: true });

  function updateVisibilityStates() {
    scheduleSyncPosition();
    const badge = document.getElementById("chess-engine-eval-badge");
    if (badge) {
      badge.style.display = userPrefs.showBadge || userPrefs.autoPlay ? "flex" : "none";
    }
  }

  function clearOverlay() {
    const svg = document.getElementById("chess-engine-overlay-svg");
    if (svg) svg.innerHTML = "";
    const host = document.getElementById("chess-engine-hologram-host");
    if (host) host.style.display = "none";
  }

  // ---------------------------------------------------------
  // Side Evaluation Bar Renderer
  // ---------------------------------------------------------
  function scoreToWhiteWinPercent(top) {
    if (!top) return 50;
    if (top.score_type === "mate") {
      return top.score > 0 ? 97 : 3;
    }
    // Standard Lichess/Stockfish win-percentage sigmoid formula
    const cp = Math.max(-1000, Math.min(1000, top.score));
    const winChance = 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
    return Math.max(4, Math.min(96, winChance));
  }

  function formatCompactEval(top) {
    if (!top) return "0.0";
    if (top.score_type === "mate") {
      return `M${Math.abs(top.score)}`;
    }
    const pawns = Math.abs(top.score / 100);
    return pawns >= 10 ? pawns.toFixed(0) : pawns.toFixed(1);
  }

  function renderEvalBar(lines) {
    if (!userPrefs.showEvalBar) {
      const existing = document.getElementById("chess-engine-eval-bar");
      if (existing) existing.style.display = "none";
      return;
    }

    const bar = ensureEvalBar();
    bar.setAttribute("data-theme", getActiveThemeKey());
    scheduleSyncPosition();

    const board = getExactBoardElement();
    const flipped = isBoardFlipped(board);
    bar.classList.toggle("is-flipped", flipped);

    const top = lines?.[0];
    const whitePct = scoreToWhiteWinPercent(top);
    const fillPct = flipped ? 100 - whitePct : whitePct;

    const fillEl = bar.querySelector(".eval-fill");
    const topTxt = bar.querySelector(".eval-top-txt");
    const botTxt = bar.querySelector(".eval-bot-txt");

    if (fillEl) {
      fillEl.style.height = `${fillPct.toFixed(1)}%`;
    }

    const label = formatCompactEval(top);
    const whiteAdvantage = !top || top.score >= 0;

    if (!flipped) {
      // Bottom = White, Top = Black
      if (whiteAdvantage) {
        topTxt.textContent = "";
        botTxt.textContent = label;
      } else {
        topTxt.textContent = label;
        botTxt.textContent = "";
      }
    } else {
      // Bottom = Black, Top = White
      if (!whiteAdvantage) {
        topTxt.textContent = "";
        botTxt.textContent = label;
      } else {
        topTxt.textContent = label;
        botTxt.textContent = "";
      }
    }
  }

  // ---------------------------------------------------------
  // Ultra-Light Clean Hologram Vector Renderer (Zero Lag)
  // ---------------------------------------------------------
  function squareToCoords(sq, flipped) {
    const fileIdx = sq.charCodeAt(0) - "a".charCodeAt(0);
    const rankIdx = parseInt(sq[1], 10) - 1;
    const col = flipped ? 7 - fileIdx : fileIdx;
    const row = flipped ? rankIdx : 7 - rankIdx;
    return {
      x: col * 100 + 50,
      y: row * 100 + 50,
      col,
      row
    };
  }

  function createSvgEl(tag, attrs = {}) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    return el;
  }

  function drawCornerBrackets(group, col, row, color, inset = 7, len = 20, strokeW = 3) {
    const x0 = col * 100 + inset;
    const y0 = row * 100 + inset;
    const x1 = (col + 1) * 100 - inset;
    const y1 = (row + 1) * 100 - inset;

    const d = [
      `M ${x0} ${y0 + len} L ${x0} ${y0} L ${x0 + len} ${y0}`,
      `M ${x1 - len} ${y0} L ${x1} ${y0} L ${x1} ${y0 + len}`,
      `M ${x0} ${y1 - len} L ${x0} ${y1} L ${x0 + len} ${y1}`,
      `M ${x1 - len} ${y1} L ${x1} ${y1} L ${x1} ${y1 - len}`
    ].join(" ");

    group.appendChild(
      createSvgEl("path", {
        d,
        fill: "none",
        stroke: color,
        "stroke-width": strokeW,
        "stroke-linecap": "square"
      })
    );
  }

  function renderHologramSquares(parent, topMove, flipped) {
    if (!topMove || topMove.length < 4) return;
    const pal = getActivePalette();
    const from = squareToCoords(topMove.slice(0, 2), flipped);
    const to = squareToCoords(topMove.slice(2, 4), flipped);

    const sqLayer = createSvgEl("g");

    // Source Square: Subtle Translucent Pad + Corner Brackets
    sqLayer.appendChild(
      createSvgEl("rect", {
        x: from.col * 100 + 5,
        y: from.row * 100 + 5,
        width: 90,
        height: 90,
        rx: 10,
        fill: pal.secondary,
        "fill-opacity": "0.14",
        stroke: pal.secondary,
        "stroke-opacity": "0.45",
        "stroke-width": "1.5"
      })
    );
    drawCornerBrackets(sqLayer, from.col, from.row, pal.secondary, 8, 15, 2.5);

    // Destination Square: Sleek Target Reticle (No Heavy Filters!)
    sqLayer.appendChild(
      createSvgEl("rect", {
        x: to.col * 100 + 4,
        y: to.row * 100 + 4,
        width: 92,
        height: 92,
        rx: 11,
        fill: pal.accent,
        "fill-opacity": "0.16",
        stroke: pal.accent,
        "stroke-opacity": "0.62",
        "stroke-width": "1.5"
      })
    );
    sqLayer.appendChild(
      createSvgEl("circle", {
        cx: to.x,
        cy: to.y,
        r: 33,
        fill: "none",
        stroke: pal.accent,
        "stroke-width": "2",
        "stroke-dasharray": "14 7",
        opacity: "0.82"
      })
    );
    drawCornerBrackets(sqLayer, to.col, to.row, pal.accent, 6, 20, 3.2);

    parent.appendChild(sqLayer);
  }

  function renderHologramArrow(parent, defs, item, rankIdx, flipped) {
    const move = item.move;
    if (!move || move.length < 4) return;
    const pal = getActivePalette();
    const theme = pal.arrows[Math.min(rankIdx, pal.arrows.length - 1)];

    const from = squareToCoords(move.slice(0, 2), flipped);
    const to = squareToCoords(move.slice(2, 4), flipped);

    const dCol = Math.abs(to.col - from.col);
    const dRow = Math.abs(to.row - from.row);
    const isKnight = (dCol === 1 && dRow === 2) || (dCol === 2 && dRow === 1);

    let ctrlX = (from.x + to.x) / 2;
    let ctrlY = (from.y + to.y) / 2;
    if (isKnight) {
      if (dRow === 2) {
        ctrlX = from.x;
        ctrlY = to.y;
      } else {
        ctrlX = to.x;
        ctrlY = from.y;
      }
      ctrlX = (from.x + to.x) * 0.275 + ctrlX * 0.45;
      ctrlY = (from.y + to.y) * 0.275 + ctrlY * 0.45;
    }

    const tx = to.x - ctrlX;
    const ty = to.y - ctrlY;
    const tDist = Math.hypot(tx, ty) || 1;
    const ux = tx / tDist;
    const uy = ty / tDist;

    const startOffset = 14;
    const fDist = Math.hypot(ctrlX - from.x, ctrlY - from.y) || 1;
    const sx = from.x + ((ctrlX - from.x) / fDist) * startOffset;
    const sy = from.y + ((ctrlY - from.y) / fDist) * startOffset;

    const tipPullback = 10;
    const tipX = to.x - ux * tipPullback;
    const tipY = to.y - uy * tipPullback;

    const headLen = 34 * theme.headScale;
    const shaftEndX = tipX - ux * (headLen * 0.68);
    const shaftEndY = tipY - uy * (headLen * 0.68);

    const pathD = isKnight
      ? `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${shaftEndX.toFixed(1)} ${shaftEndY.toFixed(1)}`
      : `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${shaftEndX.toFixed(1)} ${shaftEndY.toFixed(1)}`;

    const gradId = `holo-grad-${rankIdx}`;
    const grad = createSvgEl("linearGradient", {
      id: gradId,
      gradientUnits: "userSpaceOnUse",
      x1: sx,
      y1: sy,
      x2: tipX,
      y2: tipY
    });
    grad.appendChild(createSvgEl("stop", { offset: "0%", "stop-color": theme.secondary, "stop-opacity": "0.45" }));
    grad.appendChild(createSvgEl("stop", { offset: "65%", "stop-color": theme.primary, "stop-opacity": "0.90" }));
    grad.appendChild(createSvgEl("stop", { offset: "100%", "stop-color": theme.core, "stop-opacity": "0.98" }));
    defs.appendChild(grad);

    const group = createSvgEl("g", { opacity: theme.opacity });

    // Soft Outer Rim (fast single stroke, no blur filter)
    group.appendChild(
      createSvgEl("path", {
        d: pathD,
        fill: "none",
        stroke: theme.primary,
        "stroke-width": theme.beamWidth + 6,
        "stroke-linecap": "round",
        opacity: "0.22"
      })
    );

    // Main Hologram Beam
    group.appendChild(
      createSvgEl("path", {
        d: pathD,
        fill: "none",
        stroke: `url(#${gradId})`,
        "stroke-width": theme.beamWidth,
        "stroke-linecap": "round"
      })
    );

    // Crisp Laser Center Line
    group.appendChild(
      createSvgEl("path", {
        d: pathD,
        fill: "none",
        stroke: theme.core,
        "stroke-width": theme.coreWidth,
        "stroke-linecap": "round",
        opacity: "0.85"
      })
    );

    // Cyber-Chevron Arrowhead
    const angleDeg = (Math.atan2(uy, ux) * 180) / Math.PI;
    const sc = theme.headScale;
    const headGroup = createSvgEl("g", {
      transform: `translate(${tipX.toFixed(1)}, ${tipY.toFixed(1)}) rotate(${angleDeg.toFixed(2)}) scale(${sc})`
    });

    headGroup.appendChild(
      createSvgEl("polygon", {
        points: "2,0 -34,-18 -24,0 -34,18",
        fill: theme.primary,
        stroke: theme.core,
        "stroke-width": "1.5",
        "stroke-linejoin": "round"
      })
    );
    headGroup.appendChild(
      createSvgEl("polygon", {
        points: "-3,0 -25,-10 -19,0 -25,10",
        fill: theme.core,
        opacity: "0.82"
      })
    );

    group.appendChild(headGroup);
    parent.appendChild(group);

    // Clean Floating Tag for Best Move (#1)
    if (rankIdx === 0) {
      const scoreText =
        item.score_type === "mate"
          ? `M${item.score}`
          : `${item.score >= 0 ? "+" : ""}${(item.score / 100).toFixed(2)}`;
      const prefix = userPrefs.quickMove ? "[1] " : "";
      const label = `${prefix}${move.slice(0, 2)}→${move.slice(2, 4)} · ${scoreText}`;

      const pillW = userPrefs.quickMove ? 142 : 118;
      const pillH = 24;
      let px = to.x - pillW / 2;
      let py = to.row === 0 ? to.y + 42 : to.y - 62;
      px = Math.max(8, Math.min(800 - pillW - 8, px));
      py = Math.max(8, Math.min(800 - pillH - 8, py));

      const hud = createSvgEl("g", { transform: `translate(${px.toFixed(1)}, ${py.toFixed(1)})` });
      hud.appendChild(
        createSvgEl("rect", {
          x: 0,
          y: 0,
          width: pillW,
          height: pillH,
          rx: 7,
          fill: pal.pillBg,
          stroke: pal.accent,
          "stroke-width": "1.5"
        })
      );
      const txt = createSvgEl("text", {
        x: pillW / 2,
        y: 16.2,
        "text-anchor": "middle",
        fill: pal.pillText,
        "font-family": "Consolas, 'Segoe UI', monospace",
        "font-size": "13",
        "font-weight": "bold"
      });
      txt.textContent = label;
      hud.appendChild(txt);
      parent.appendChild(hud);
    } else if (userPrefs.quickMove && rankIdx <= 2) {
      // Compact numeric badge (#2 / #3) at destination when Quick Move is enabled
      const bx = Math.max(16, Math.min(784, to.x + 28));
      const by = Math.max(16, Math.min(784, to.y - 28));
      const numGroup = createSvgEl("g", { transform: `translate(${bx.toFixed(1)}, ${by.toFixed(1)})` });
      numGroup.appendChild(
        createSvgEl("circle", {
          cx: 0,
          cy: 0,
          r: 12,
          fill: pal.pillBg,
          stroke: theme.primary,
          "stroke-width": "1.8"
        })
      );
      const numTxt = createSvgEl("text", {
        x: 0,
        y: 4.5,
        "text-anchor": "middle",
        fill: pal.pillText,
        "font-family": "Consolas, 'Segoe UI', monospace",
        "font-size": "12",
        "font-weight": "bold"
      });
      numTxt.textContent = String(rankIdx + 1);
      numGroup.appendChild(numTxt);
      parent.appendChild(numGroup);
    }
  }

  function renderOverlay(lines) {
    const board = getExactBoardElement();
    if (!board || !userPrefs.enabled) {
      clearOverlay();
      return;
    }

    const { svg } = ensureHologramSvg();
    scheduleSyncPosition();
    svg.innerHTML = "";

    if (!lines || lines.length === 0) return;

    const defs = createSvgEl("defs");
    svg.appendChild(defs);

    const flipped = isBoardFlipped(board);
    renderHologramSquares(svg, lines[0]?.move, flipped);

    const pal = getActivePalette();
    const topLines = lines.slice(0, 3);
    for (let i = topLines.length - 1; i >= 0; i--) {
      const rankIdx = Math.min((topLines[i].rank || i + 1) - 1, pal.arrows.length - 1);
      renderHologramArrow(svg, defs, topLines[i], rankIdx, flipped);
    }
  }

  // ---------------------------------------------------------
  // Bottom Evaluation Pill
  // ---------------------------------------------------------
  function ensureBadge() {
    let badge = document.getElementById("chess-engine-eval-badge");
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "chess-engine-eval-badge";
      document.body.appendChild(badge);
    }
    return badge;
  }

  function renderBadge(lines, engine) {
    if (!userPrefs.showBadge && !userPrefs.autoPlay) {
      const existing = document.getElementById("chess-engine-eval-badge");
      if (existing) existing.style.display = "none";
      return;
    }
    const badge = ensureBadge();
    badge.setAttribute("data-theme", getActiveThemeKey());
    badge.style.display = "flex";
    const top = lines[0];
    badge.textContent = "";
    const dot = document.createElement("span");
    dot.className = userPrefs.autoPlay ? "holo-dot is-auto" : "holo-dot";
    badge.appendChild(dot);

    if (userPrefs.autoPlay) {
      const autoChip = document.createElement("span");
      autoChip.className = `auto-pill state-${autoState.toLowerCase()}`;
      const modeTag = (TIME_PROFILES[userPrefs.autoPlayMode]?.label || userPrefs.autoPlayMode).toUpperCase();
      const gameTag = userPrefs.autoNextGame
        ? ` · G${gamesPlayedCount}${userPrefs.autoMaxGames > 0 ? `/${userPrefs.autoMaxGames}` : ""}`
        : "";
      let note = autoStatusNote;
      if (autoState === "NEXT_GAME_WAIT" && nextGameCountdownEnd > Date.now()) {
        note = `${((nextGameCountdownEnd - Date.now()) / 1000).toFixed(1)}s`;
      }
      autoChip.textContent = note
        ? `AUTO ${modeTag} · ${autoState} (${note})${gameTag}`
        : `AUTO ${modeTag} · ${autoState}${gameTag}`;
      badge.appendChild(autoChip);
    }

    if (!userPrefs.showBadge) return;

    if (!top) {
      const meta = document.createElement("span");
      meta.className = "eval-meta";
      meta.textContent = boardStatus;
      badge.appendChild(meta);
      return;
    }
    const scoreText =
      top.score_type === "mate"
        ? `M${top.score}`
        : `${top.score >= 0 ? "+" : ""}${(top.score / 100).toFixed(2)}`;
    const engName = engine?.name || "Engine";
    const scoreEl = document.createElement("span");
    scoreEl.className = "eval-score";
    scoreEl.textContent = scoreText;
    const moveEl = document.createElement("span");
    moveEl.className = "eval-move";
    moveEl.textContent = top.move;
    const metaEl = document.createElement("span");
    metaEl.className = "eval-meta";
    metaEl.textContent = `D${top.depth} · ${engName}`;
    badge.appendChild(scoreEl);
    badge.appendChild(moveEl);
    badge.appendChild(metaEl);
  }

  // ---------------------------------------------------------
  // Popup Communication
  // ---------------------------------------------------------
  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg.type === "GET_STATUS") {
      requestBridgeScan(false);
      sendResponse({
        connected: isConnected,
        boardStatus,
        prefs: userPrefs,
        serverState,
        lines: currentLines,
        autoState,
        autoStatusNote,
        gamesPlayedCount,
        clockSec: lastBridgeClockSec,
        nextGameInMs: nextGameCountdownEnd > Date.now() ? nextGameCountdownEnd - Date.now() : 0,
        gameOver: lastBridgeGameOver
      });
      return true;
    }

    if (msg.type === "FORCE_ANALYZE") {
      requestBridgeScan(true);
      sendResponse({ ok: true, boardStatus });
      return true;
    }

    if (msg.type === "SET_AUTO_PLAY") {
      const ok = setAutoPlayEnabled(!!msg.enabled, "Popup");
      sendResponse({ ok, autoPlay: userPrefs.autoPlay, autoState });
      return true;
    }

    if (msg.type === "UPDATE_PREFS") {
      applyPrefsUpdate(msg.prefs || {}, "Popup");
      sendResponse({ ok: true, autoPlay: userPrefs.autoPlay, autoState });
      return true;
    }

    if (msg.type === "SEND_SERVER") {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(msg.payload));
        if (msg.payload.type === "select_engine" || msg.payload.type === "update_settings") {
          setTimeout(() => requestBridgeScan(true), 250);
        }
        sendResponse({ ok: true });
      } else {
        sendResponse({ ok: false });
      }
      return true;
    }
  });

  connectWS();
  setTimeout(() => requestBridgeScan(true), 400);
})();
