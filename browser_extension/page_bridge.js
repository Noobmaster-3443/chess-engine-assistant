(() => {
  let cachedBoard = null;
  let lastPostedFen = "";
  let lastPostedFlipped = null;
  let lastPostedGameOver = null;
  let lastPostedPlayingAs = null;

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
      ".game-over-modal-container, .game-over-header-component, [data-cy='game-over-modal'], .board-modal-container .game-over-modal-content"
    );
    if (modal) {
      const r = modal.getBoundingClientRect();
      if (r.width > 40 && r.height > 40) return true;
    }
    return false;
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

  function readAndPostBoard(force = false) {
    const board = findMainBoard();
    if (!board) {
      if (force || lastPostedFen !== "__NONE__") {
        lastPostedFen = "__NONE__";
        lastPostedGameOver = false;
        lastPostedPlayingAs = null;
        window.postMessage(
          {
            source: "CHESS_ENGINE_BRIDGE",
            fen: null,
            gameOver: false,
            playingAs: null,
            status: "ไม่พบกระดานหมากรุกในหน้านี้"
          },
          "*"
        );
      }
      return;
    }

    const gameOver = detectGameOver(board);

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

          if (
            !force &&
            fen === lastPostedFen &&
            flipped === lastPostedFlipped &&
            gameOver === lastPostedGameOver &&
            playingAs === lastPostedPlayingAs
          ) {
            return;
          }
          lastPostedFen = fen;
          lastPostedFlipped = flipped;
          lastPostedGameOver = gameOver;
          lastPostedPlayingAs = playingAs;

          window.postMessage(
            {
              source: "CHESS_ENGINE_BRIDGE",
              fen,
              flipped,
              playingAs,
              gameOver,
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
    if (
      domRes?.fen &&
      (force ||
        domRes.fen !== lastPostedFen ||
        domRes.flipped !== lastPostedFlipped ||
        gameOver !== lastPostedGameOver ||
        playingAs !== lastPostedPlayingAs)
    ) {
      lastPostedFen = domRes.fen;
      lastPostedFlipped = domRes.flipped;
      lastPostedGameOver = gameOver;
      lastPostedPlayingAs = playingAs;
      window.postMessage(
        {
          source: "CHESS_ENGINE_BRIDGE",
          fen: domRes.fen,
          flipped: !!domRes.flipped,
          playingAs,
          gameOver,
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
    }
  });

  setInterval(() => readAndPostBoard(false), 100);
  setTimeout(() => readAndPostBoard(true), 300);
})();
