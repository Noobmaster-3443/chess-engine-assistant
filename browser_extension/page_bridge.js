(() => {
  let cachedBoard = null;
  let lastPostedFen = "";
  let lastPostedFlipped = null;
  let lastPostedGameOver = null;
  let lastPostedGameResult = null;
  let lastPostedPlayingAs = null;
  let lastPostedClockBucket = null;
  let lastPostedUrl = "";

  function collectElements(root, out = []) {
    if (!root || !root.querySelectorAll) return out;
    const all = root.querySelectorAll("*");
    for (const el of all) {
      out.push(el);
      if (el.shadowRoot) {
        collectElements(el.shadowRoot, out);
      }
    }
    return out;
  }

  function findMainBoard() {
    if (cachedBoard && cachedBoard.isConnected) {
      const r = cachedBoard.getBoundingClientRect();
      if (r.width >= 180 && r.height >= 180) {
        return cachedBoard;
      }
    }

    // Fast path: direct query without walking whole DOM
    const direct = document.querySelectorAll("wc-chess-board, chess-board");
    for (const b of direct) {
      const r = b.getBoundingClientRect();
      if (r.width >= 180 && r.height >= 180) {
        cachedBoard = b;
        return b;
      }
    }

    // Fallback shadow DOM search only if direct query missed
    const all = collectElements(document);
    let best = null;
    let bestScore = -1;
    for (const b of all) {
      const tag = (b.tagName || "").toLowerCase();
      if (
        tag !== "wc-chess-board" &&
        tag !== "chess-board" &&
        !b.classList?.contains("board")
      ) {
        continue;
      }
      const r = b.getBoundingClientRect();
      if (r.width < 180 || r.height < 180) continue;
      const isSquare = Math.abs(r.width - r.height) <= 6 ? 2000 : 0;
      const hasGame = b.game && typeof b.game.getFEN === "function" ? 6000 : 0;
      const score = isSquare + hasGame + r.width;
      if (score > bestScore) {
        bestScore = score;
        best = b;
      }
    }
    cachedBoard = best;
    return best;
  }

  function extractPieceCodeFromStyleOrTag(el) {
    const pieceMap = {
      wp: "P", wn: "N", wb: "B", wr: "R", wq: "Q", wk: "K",
      bp: "p", bn: "n", bb: "b", br: "r", bq: "q", bk: "k"
    };

    if (el.classList) {
      for (const cls of el.classList) {
        const low = cls.toLowerCase();
        if (pieceMap[low]) return pieceMap[low];
        const m = low.match(/(?:^|[-_])([wb][pnbrqk])(?:$|[-_])/);
        if (m && pieceMap[m[1]]) return pieceMap[m[1]];
      }
    }

    const dp = el.getAttribute?.("data-piece");
    if (dp && pieceMap[dp.toLowerCase()]) return pieceMap[dp.toLowerCase()];

    const inlineBg = el.style?.backgroundImage || "";
    const bgMatch = inlineBg.match(/\/([wb][pnbrqk])(?:_[a-z0-9]+)?\.(?:png|svg|webp)/i);
    if (bgMatch && pieceMap[bgMatch[1].toLowerCase()]) {
      return pieceMap[bgMatch[1].toLowerCase()];
    }
    return null;
  }

  function extractDomFallback(board) {
    const inner = collectElements(board.shadowRoot || board);
    const bRect = board.getBoundingClientRect();
    if (bRect.width < 100 || bRect.height < 100) return null;

    const flipped =
      board.classList?.contains("flipped") ||
      board.getAttribute?.("flipped") === "true";

    const grid = Array.from({ length: 8 }, () => Array(8).fill(""));
    let count = 0;

    for (const el of inner) {
      if (el.classList?.contains("dragging")) continue;
      const code = extractPieceCodeFromStyleOrTag(el);
      if (!code) continue;

      const pRect = el.getBoundingClientRect();
      if (pRect.width < 8 || pRect.height < 8) continue;

      const cx = pRect.left + pRect.width / 2;
      const cy = pRect.top + pRect.height / 2;
      const col = Math.floor((cx - bRect.left) / (bRect.width / 8));
      const row = Math.floor((cy - bRect.top) / (bRect.height / 8));
      if (col >= 0 && col <= 7 && row >= 0 && row <= 7) {
        const file = flipped ? 8 - col : col + 1;
        const rank = flipped ? row + 1 : 8 - row;
        grid[8 - rank][file - 1] = code;
        count++;
      }
    }

    if (count === 0) return null;

    const rows = grid.map((row) => {
      let s = "";
      let empty = 0;
      for (const cell of row) {
        if (!cell) empty++;
        else {
          if (empty > 0) {
            s += empty;
            empty = 0;
          }
          s += cell;
        }
      }
      if (empty > 0) s += empty;
      return s;
    });

    const moveNodes = document.querySelectorAll(
      "wc-simple-move-list .node, .move-list .node, .vertical-move-list .node"
    );
    const turn = moveNodes.length % 2 === 0 ? "w" : "b";

    return {
      fen: `${rows.join("/")} ${turn} KQkq - 0 1`,
      flipped,
      status: `อ่านกระดานสำเร็จ (DOM · ตา${turn === "w" ? "ขาว" : "ดำ"})`
    };
  }

  function detectGameOver(board) {
    try {
      if (board?.game) {
        if (typeof board.game.isGameOver === "function" && board.game.isGameOver()) {
          return true;
        }
        if (typeof board.game.getGameResult === "function") {
          const res = board.game.getGameResult();
          if (res && res !== "ongoing") return true;
        }
      }
    } catch (e) {}

    const modal = document.querySelector(
      ".game-over-modal-container, .game-over-header-component, [data-cy='game-over-modal'], .board-modal-container .game-over-modal-content, .modal-game-over-component, .live-game-over-component"
    );
    if (modal) {
      const r = modal.getBoundingClientRect();
      if (r.width > 40 && r.height > 40) return true;
    }
    return false;
  }

  function mapResultToken(token, playingAs) {
    if (!token) return null;
    const s = String(token).toLowerCase().trim();
    if (!s || s === "*" || s === "ongoing") return null;
    if (/abort|ยกเลิก/.test(s)) return "aborted";
    if (/1\/2|0\.5|\bdraw\b|\bdrawn\b|stalemate|repetition|insufficient|50move|50-move|agreed|agreement|timevsinsufficient|เสมอ/.test(s)) {
      return "draw";
    }
    if (s === "1-0" || s === "white" || s === "w") {
      return playingAs === "b" ? "loss" : "win";
    }
    if (s === "0-1" || s === "black" || s === "b") {
      return playingAs === "b" ? "win" : "loss";
    }
    if (s === "win" || s === "won") return "win";
    if (s === "loss" || s === "lost" || s === "lose" || s === "checkmated" || s === "resigned" || s === "timeout" || s === "abandoned") {
      return "loss";
    }
    return null;
  }

  function detectGameResult(board, playingAs) {
    // 1. PGN / Headers Result tag (works across English, Thai, bot & live games)
    try {
      if (board?.game) {
        if (typeof board.game.getHeaders === "function") {
          const hdrs = board.game.getHeaders();
          if (hdrs?.Result) {
            const mapped = mapResultToken(hdrs.Result, playingAs);
            if (mapped) return mapped;
          }
        }
        if (typeof board.game.getPGN === "function") {
          const pgn = board.game.getPGN();
          if (pgn && typeof pgn === "string") {
            const m = pgn.match(/\[Result\s+"([^"]+)"\]/i);
            if (m && m[1]) {
              const mapped = mapResultToken(m[1], playingAs);
              if (mapped) return mapped;
            }
          }
        }
        if (typeof board.game.getGameResult === "function") {
          const res = board.game.getGameResult();
          if (res && res !== "ongoing") {
            if (typeof res === "string") {
              const mapped = mapResultToken(res, playingAs);
              if (mapped) return mapped;
            } else if (typeof res === "object") {
              if (res.isDraw === true) return "draw";
              if (res.isAborted === true) return "aborted";
              const cand = res.result || res.winner || res.winnerColor || res.color || "";
              const mapped = mapResultToken(cand, playingAs);
              if (mapped) return mapped;
              const asStr = JSON.stringify(res).toLowerCase();
              if (/abort/.test(asStr)) return "aborted";
              if (/\bdraw\b|stalemate|repetition|insufficient|1\/2|0\.5/.test(asStr)) return "draw";
              if (/"winner"\s*:\s*(?:"w"|"white"|1)\b|"result"\s*:\s*"1-0"/.test(asStr)) {
                return playingAs === "b" ? "loss" : "win";
              }
              if (/"winner"\s*:\s*(?:"b"|"black"|2)\b|"result"\s*:\s*"0-1"/.test(asStr)) {
                return playingAs === "b" ? "win" : "loss";
              }
              if (/"white"\s*:\s*\{[^}]*"result"\s*:\s*"win"/.test(asStr)) {
                return playingAs === "b" ? "loss" : "win";
              }
              if (/"black"\s*:\s*\{[^}]*"result"\s*:\s*"win"/.test(asStr)) {
                return playingAs === "b" ? "win" : "loss";
              }
            }
          }
        }
      }
    } catch (e) {}

    // 2. Game-over modal title / body text (English & Thai)
    const selectors = [
      ".game-over-header-component .header-title-component",
      ".game-over-header-component",
      "[data-cy='game-over-modal'] .header-title-component",
      ".game-over-modal-content .header-title-component",
      ".modal-game-over-component .header-title-component",
      ".game-over-modal-container",
      ".game-over-modal-content",
      ".modal-game-over-component",
      ".live-game-over-component"
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 20 || r.height < 12) continue;
      const txt = (el.textContent || "").replace(/\s+/g, " ").trim().toLowerCase();
      if (!txt) continue;

      if (/game\s+aborted|\baborted\b|เกมถูกยกเลิก/.test(txt)) {
        return "aborted";
      }
      if (/\bdraw\b|\bdrawn\b|stalemate|repetition|insufficient|agreement|50-move|½\s*-\s*½|เสมอ/.test(txt)) {
        return "draw";
      }
      if (/you\s+won|won!|\bwon\b|\bvictory\b|คุณชนะ/.test(txt)) {
        return "win";
      }
      if (/you\s+lost|lost!|\blost\b|\bdefeat\b|คุณแพ้/.test(txt)) {
        return "loss";
      }
      if (/white\s+won|white\s+wins|ขาวชนะ/.test(txt)) {
        return playingAs === "b" ? "loss" : "win";
      }
      if (/black\s+won|black\s+wins|ดำชนะ/.test(txt)) {
        return playingAs === "b" ? "win" : "loss";
      }
      if (/\b1\s*-\s*0\b/.test(txt)) {
        return playingAs === "b" ? "loss" : "win";
      }
      if (/\b0\s*-\s*1\b/.test(txt)) {
        return playingAs === "b" ? "win" : "loss";
      }
    }

    // 3. Fallback: player score badges / winner class on bottom vs top player cards
    const bottomEl = document.querySelector("#board-layout-player-bottom, .board-layout-player-bottom, .player-bottom");
    const topEl = document.querySelector("#board-layout-player-top, .board-layout-player-top, .player-top");
    if (bottomEl && topEl) {
      const bottomWin = !!bottomEl.querySelector(".game-over-player-win, .winner-icon, .icon-crown, .player-rating-won");
      const topWin = !!topEl.querySelector(".game-over-player-win, .winner-icon, .icon-crown, .player-rating-won");
      if (bottomWin && !topWin) return "win";
      if (topWin && !bottomWin) return "loss";
    }

    return "unknown";
  }

  function getBoardPlayingAs(board, flipped) {
    try {
      if (board?.game && typeof board.game.getPlayingAs === "function") {
        const pa = board.game.getPlayingAs();
        if (pa === 1) return "w";
        if (pa === 2) return "b";
      }
    } catch (e) {}
    return flipped ? "b" : "w";
  }

  function getCurrentFenRaw(board) {
    if (board?.game && typeof board.game.getFEN === "function") {
      try {
        const fen = board.game.getFEN();
        if (fen && typeof fen === "string" && fen.includes("/")) return fen;
      } catch (e) {}
    }
    const domRes = extractDomFallback(board);
    return domRes?.fen || null;
  }

  function parseClockText(text) {
    if (!text || typeof text !== "string") return null;
    const cleaned = text.trim();
    const m = cleaned.match(/(\d+):(\d{2})(?::(\d{2}))?(?:\.(\d))?/);
    if (!m) return null;
    if (m[3] !== undefined) {
      return parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60 + parseInt(m[3], 10);
    }
    const mins = parseInt(m[1], 10);
    const secs = parseInt(m[2], 10);
    const dec = m[4] ? parseInt(m[4], 10) / 10 : 0;
    return mins * 60 + secs + dec;
  }

  function readPlayerClockSeconds() {
    const selectors = [
      "#board-layout-player-bottom .clock-time-monospace",
      ".board-layout-player-bottom .clock-time-monospace",
      "#board-layout-player-bottom [data-cy*='clock']",
      ".clock-bottom .clock-time-monospace",
      ".clock-bottom",
      "[data-cy='clock-bottom']",
      ".player-bottom .clock-time-monospace"
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 10 || r.height < 10) continue;
      const parsed = parseClockText(el.textContent || "");
      if (parsed !== null && Number.isFinite(parsed)) {
        return parsed;
      }
    }
    return null;
  }

  function clockBucket(sec) {
    if (sec === null || !Number.isFinite(sec)) return null;
    if (sec < 15) return Math.floor(sec); // precise under 15s for time scramble
    if (sec < 60) return Math.floor(sec / 5) * 5;
    return Math.floor(sec / 15) * 15;
  }

  function isElementVisibleAndEnabled(el) {
    if (!el || el.disabled) return false;
    if (el.getAttribute?.("aria-disabled") === "true") return false;
    const r = el.getBoundingClientRect();
    if (r.width < 12 || r.height < 12) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || parseFloat(style.opacity || "1") <= 0.05) {
      return false;
    }
    return true;
  }

  function clickNextGameButton(preference = "new", attemptId = null) {
    const postRes = (ok, label = "", error = "") => {
      window.postMessage(
        {
          source: "CHESS_ENGINE_NEXT_GAME_RESULT",
          ok,
          label,
          preference,
          attemptId,
          error
        },
        "*"
      );
    };

    const scopes = [
      document.querySelector(".game-over-modal-container, .game-over-modal-content, [data-cy='game-over-modal']"),
      document.querySelector(".game-over-buttons-component, .game-over-header-component"),
      document.querySelector("#board-layout-sidebar, .board-layout-sidebar"),
      document
    ].filter(Boolean);

    const denyRe = /\b(review|analysis|share|close|dismiss|report|cancel|decline|draw|resign|abort|settings|hint|flip|lesson|puzzle|coach)\b/i;
    const rematchPatterns = [
      /rematch/i,
      /play again/i,
      /try again/i,
      /\bretry\b/i,
      /เล่นอีกครั้ง/,
      /ท้าซ้ำ/
    ];
    const newGamePatterns = [
      /new game/i,
      /next game/i,
      /new\s*\d/i,
      /\bnew\b/i,
      /next bot/i,
      /\bnext\b/i,
      /play\s*now/i,
      /เกมใหม่/,
      /เกมต่อไป/
    ];

    const preferredLists =
      preference === "rematch"
        ? [rematchPatterns, newGamePatterns]
        : [newGamePatterns, rematchPatterns];

    const preferredDataCy =
      preference === "rematch"
        ? ["[data-cy*='rematch']", "[data-cy*='play-again']", "[data-cy*='new-game']", "[data-cy*='next']"]
        : ["[data-cy*='new-game']", "[data-cy*='next']", "[data-cy*='rematch']", "[data-cy*='play-again']"];

    // 1. Direct data-cy selectors inside modal/sidebar first
    for (const scope of scopes) {
      for (const sel of preferredDataCy) {
        const candidates = scope.querySelectorAll(sel);
        for (const el of candidates) {
          if (!isElementVisibleAndEnabled(el)) continue;
          const label = (el.textContent || el.getAttribute("aria-label") || sel).trim();
          if (denyRe.test(label)) continue;
          try {
            el.click();
            postRes(true, label.slice(0, 40));
            return;
          } catch (e) {}
        }
      }
    }

    // 2. Text / aria-label matching on visible buttons
    for (const patterns of preferredLists) {
      for (const scope of scopes) {
        const buttons = scope.querySelectorAll("button, a[role='button'], [role='button']");
        for (const btn of buttons) {
          if (!isElementVisibleAndEnabled(btn)) continue;
          const text = (btn.textContent || "").replace(/\s+/g, " ").trim();
          const aria = (btn.getAttribute?.("aria-label") || "").trim();
          const combined = `${text} ${aria}`.trim();
          if (!combined || denyRe.test(combined)) continue;
          if (patterns.some((re) => re.test(combined))) {
            try {
              const r = btn.getBoundingClientRect();
              dispatchPointerClick(btn, r.left + r.width / 2, r.top + r.height / 2);
              btn.click();
              postRes(true, (text || aria).slice(0, 40));
              return;
            } catch (e) {}
          }
        }
      }
    }

    postRes(false, "", "Next game button not found");
  }

  function readAndPostBoard(force = false) {
    const board = findMainBoard();
    if (!board) {
      if (force || lastPostedFen !== "__NONE__") {
        lastPostedFen = "__NONE__";
        lastPostedGameOver = false;
        lastPostedGameResult = null;
        lastPostedPlayingAs = null;
        lastPostedClockBucket = null;
        window.postMessage(
          {
            source: "CHESS_ENGINE_BRIDGE",
            fen: null,
            gameOver: false,
            gameResult: null,
            playingAs: null,
            clockSec: null,
            status: "ไม่พบกระดานหมากรุกในหน้านี้"
          },
          "*"
        );
      }
      return;
    }

    const gameOver = detectGameOver(board);
    const clockSec = readPlayerClockSeconds();
    const clkBkt = clockBucket(clockSec);
    const gameUrl = window.location.href || "";

    if (board.game && typeof board.game.getFEN === "function") {
      try {
        const fen = board.game.getFEN();
        if (fen && typeof fen === "string" && fen.includes("/")) {
          const parts = fen.split(" ");
          const turn = parts[1] || "w";
          let flipped = false;
          if (typeof board.game.getPlayingAs === "function") {
            flipped = board.game.getPlayingAs() === 2;
          } else {
            flipped =
              board.classList?.contains("flipped") ||
              board.getAttribute?.("flipped") === "true";
          }
          const playingAs = getBoardPlayingAs(board, flipped);
          const gameResult = gameOver ? detectGameResult(board, playingAs) : null;

          if (
            !force &&
            fen === lastPostedFen &&
            flipped === lastPostedFlipped &&
            gameOver === lastPostedGameOver &&
            gameResult === lastPostedGameResult &&
            playingAs === lastPostedPlayingAs &&
            clkBkt === lastPostedClockBucket &&
            gameUrl === lastPostedUrl
          ) {
            return;
          }
          lastPostedFen = fen;
          lastPostedFlipped = flipped;
          lastPostedGameOver = gameOver;
          lastPostedGameResult = gameResult;
          lastPostedPlayingAs = playingAs;
          lastPostedClockBucket = clkBkt;
          lastPostedUrl = gameUrl;

          window.postMessage(
            {
              source: "CHESS_ENGINE_BRIDGE",
              fen,
              flipped,
              playingAs,
              gameOver,
              gameResult,
              gameUrl,
              clockSec,
              status: gameOver
                ? "จบเกมแล้ว"
                : `อ่านกระดานสำเร็จ (ตา${turn === "w" ? "ขาว" : "ดำ"})`
            },
            "*"
          );
          return;
        }
      } catch (e) {}
    }

    const domRes = extractDomFallback(board);
    const playingAs = getBoardPlayingAs(board, !!domRes?.flipped);
    const gameResult = gameOver ? detectGameResult(board, playingAs) : null;
    if (
      domRes?.fen &&
      (force ||
        domRes.fen !== lastPostedFen ||
        domRes.flipped !== lastPostedFlipped ||
        gameOver !== lastPostedGameOver ||
        gameResult !== lastPostedGameResult ||
        playingAs !== lastPostedPlayingAs ||
        clkBkt !== lastPostedClockBucket ||
        gameUrl !== lastPostedUrl)
    ) {
      lastPostedFen = domRes.fen;
      lastPostedFlipped = domRes.flipped;
      lastPostedGameOver = gameOver;
      lastPostedGameResult = gameResult;
      lastPostedPlayingAs = playingAs;
      lastPostedClockBucket = clkBkt;
      lastPostedUrl = gameUrl;
      window.postMessage(
        {
          source: "CHESS_ENGINE_BRIDGE",
          fen: domRes.fen,
          flipped: !!domRes.flipped,
          playingAs,
          gameOver,
          gameResult,
          gameUrl,
          clockSec,
          status: gameOver ? "จบเกมแล้ว" : domRes.status
        },
        "*"
      );
    }
  }

  function getBoardGridRect(board) {
    if (!board) return null;
    const inner =
      board.shadowRoot?.querySelector(".board, svg.coordinates, svg.arrows") ||
      board.querySelector("svg.coordinates, svg.arrows");
    if (inner) {
      const ir = inner.getBoundingClientRect();
      if (ir.width >= 100 && ir.height >= 100 && Math.abs(ir.width - ir.height) <= 8) {
        return ir;
      }
    }
    const r = board.getBoundingClientRect();
    if (r.width < 100 || r.height < 100) return null;
    const size = Math.min(r.width, r.height);
    return {
      left: r.left + (r.width - size) / 2,
      top: r.top + (r.height - size) / 2,
      width: size,
      height: size
    };
  }

  function getSquareCenter(board, sq) {
    const r = getBoardGridRect(board);
    if (!r) return null;
    let flipped = false;
    if (board.game && typeof board.game.getPlayingAs === "function") {
      flipped = board.game.getPlayingAs() === 2;
    } else {
      flipped =
        board.classList?.contains("flipped") ||
        board.getAttribute?.("flipped") === "true";
    }
    const fileIdx = sq.charCodeAt(0) - 97;
    const rankIdx = parseInt(sq[1], 10) - 1;
    if (fileIdx < 0 || fileIdx > 7 || rankIdx < 0 || rankIdx > 7) return null;
    const col = flipped ? 7 - fileIdx : fileIdx;
    const row = flipped ? rankIdx : 7 - rankIdx;
    return {
      x: r.left + ((col + 0.5) * r.width) / 8,
      y: r.top + ((row + 0.5) * r.height) / 8
    };
  }

  function dispatchPointerClick(target, x, y) {
    const base = {
      bubbles: true,
      cancelable: true,
      composed: true,
      clientX: x,
      clientY: y,
      button: 0,
      buttons: 1
    };
    try {
      target.dispatchEvent(new PointerEvent("pointerdown", { ...base, pointerId: 1, pointerType: "mouse", isPrimary: true }));
    } catch (e) {}
    target.dispatchEvent(new MouseEvent("mousedown", base));
    try {
      target.dispatchEvent(new PointerEvent("pointerup", { ...base, buttons: 0, pointerId: 1, pointerType: "mouse", isPrimary: true }));
    } catch (e) {}
    target.dispatchEvent(new MouseEvent("mouseup", { ...base, buttons: 0 }));
    target.dispatchEvent(new MouseEvent("click", { ...base, buttons: 0 }));
  }

  function clickPromotionPiece(board, promoChar, triesLeft = 6) {
    if (!promoChar || triesLeft <= 0) return;
    const piece = promoChar.toLowerCase();
    const sel = [
      `.promotion-piece.w${piece}`,
      `.promotion-piece.b${piece}`,
      `[data-piece="w${piece}"]`,
      `[data-piece="b${piece}"]`,
      `.promotion-window .${piece}`
    ].join(", ");
    const btn = (board.shadowRoot || board).querySelector(sel) || document.querySelector(sel);
    if (btn) {
      const r = btn.getBoundingClientRect();
      if (r.width > 5 && r.height > 5) {
        dispatchPointerClick(btn, r.left + r.width / 2, r.top + r.height / 2);
        setTimeout(() => readAndPostBoard(true), 80);
        return;
      }
    }
    setTimeout(() => clickPromotionPiece(board, promoChar, triesLeft - 1), 65);
  }

  function executeMove(move, rank, meta = {}) {
    const { attemptId = null, source = "quick", fenBefore = "" } = meta || {};
    const placementBefore = (fenBefore || "").split(" ")[0];

    const postResult = (ok, method, error = "", extra = {}) => {
      window.postMessage(
        {
          source: "CHESS_ENGINE_MOVE_RESULT",
          ok,
          move,
          rank,
          method,
          error,
          attemptId,
          moveSource: source,
          ...extra
        },
        "*"
      );
    };

    if (!move || typeof move !== "string" || move.length < 4) {
      postResult(false, "none", "Invalid move", { verified: false });
      return;
    }

    const board = findMainBoard();
    if (!board) {
      postResult(false, "none", "No board", { verified: false });
      return;
    }

    const from = move.slice(0, 2);
    const to = move.slice(2, 4);
    const promotion = move.length >= 5 ? move[4].toLowerCase() : undefined;
    const beforeNow = placementBefore || (getCurrentFenRaw(board) || "").split(" ")[0];

    const verifyAndReport = (method, delayMs = 130, canRecheck = true) => {
      setTimeout(() => {
        const fenAfter = getCurrentFenRaw(board) || "";
        const placementAfter = fenAfter.split(" ")[0];
        const changed = !!(beforeNow && placementAfter && placementAfter !== beforeNow);
        if (!changed && canRecheck) {
          // One extra wait for animations / network roundtrip / promotion dialog
          setTimeout(() => {
            const fenAfter2 = getCurrentFenRaw(board) || "";
            const placementAfter2 = fenAfter2.split(" ")[0];
            const changed2 = !!(beforeNow && placementAfter2 && placementAfter2 !== beforeNow);
            postResult(changed2, method, changed2 ? "" : "Position unchanged", {
              verified: changed2,
              fenAfter: fenAfter2
            });
            readAndPostBoard(true);
          }, 260);
          return;
        }
        postResult(changed, method, changed ? "" : "Position unchanged", {
          verified: changed,
          fenAfter
        });
        readAndPostBoard(true);
      }, delayMs);
    };

    // 1. Fast path: Chess.com Board API
    if (board.game && typeof board.game.move === "function") {
      try {
        const res = board.game.move({
          from,
          to,
          ...(promotion ? { promotion } : {}),
          animate: false,
          userGenerated: true
        });
        if (res !== false && res !== null) {
          verifyAndReport("api", 80, true);
          return;
        }
      } catch (e) {}
    }

    // 2. Fallback: simulated pointer click-click on square centers
    const pFrom = getSquareCenter(board, from);
    const pTo = getSquareCenter(board, to);
    if (!pFrom || !pTo) {
      postResult(false, "click", "Square coords failed", { verified: false });
      return;
    }

    const fromTarget = document.elementFromPoint(pFrom.x, pFrom.y) || board;
    dispatchPointerClick(fromTarget, pFrom.x, pFrom.y);

    setTimeout(() => {
      const toTarget = document.elementFromPoint(pTo.x, pTo.y) || board;
      dispatchPointerClick(toTarget, pTo.x, pTo.y);
      if (promotion) {
        setTimeout(() => clickPromotionPiece(board, promotion, 6), 80);
        verifyAndReport("click", 240, true);
      } else {
        verifyAndReport("click", 150, true);
      }
    }, 45);
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    if (event.data?.source === "CHESS_ENGINE_REQUEST_SCAN") {
      readAndPostBoard(true);
    } else if (event.data?.source === "CHESS_ENGINE_DO_MOVE") {
      executeMove(event.data.move, event.data.rank, event.data.meta);
    } else if (event.data?.source === "CHESS_ENGINE_NEXT_GAME") {
      clickNextGameButton(event.data.preference || "new", event.data.attemptId);
    }
  });

  setInterval(() => readAndPostBoard(false), 100);
  setTimeout(() => readAndPostBoard(true), 300);
})();
