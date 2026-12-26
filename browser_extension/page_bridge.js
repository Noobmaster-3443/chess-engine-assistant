(() => {
  let cachedBoard = null;
  let lastPostedFen = "";
  let lastPostedFlipped = null;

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

  function readAndPostBoard(force = false) {
    const board = findMainBoard();
    if (!board) {
      if (force || lastPostedFen !== "__NONE__") {
        lastPostedFen = "__NONE__";
        window.postMessage(
          {
            source: "CHESS_ENGINE_BRIDGE",
            fen: null,
            status: "ไม่พบกระดานหมากรุกในหน้านี้"
          },
          "*"
        );
      }
      return;
    }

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

          if (!force && fen === lastPostedFen && flipped === lastPostedFlipped) {
            return;
          }
          lastPostedFen = fen;
          lastPostedFlipped = flipped;

          window.postMessage(
            {
              source: "CHESS_ENGINE_BRIDGE",
              fen,
              flipped,
              status: `อ่านกระดานสำเร็จ (ตา${turn === "w" ? "ขาว" : "ดำ"})`
            },
            "*"
          );
          return;
        }
      } catch (e) {}
    }

    const domRes = extractDomFallback(board);
    if (domRes?.fen && (force || domRes.fen !== lastPostedFen || domRes.flipped !== lastPostedFlipped)) {
      lastPostedFen = domRes.fen;
      lastPostedFlipped = domRes.flipped;
      window.postMessage(
        {
          source: "CHESS_ENGINE_BRIDGE",
          fen: domRes.fen,
          flipped: !!domRes.flipped,
          status: domRes.status
        },
        "*"
      );
    }
  }

  function getSquareCenter(board, sq) {
    const r = board.getBoundingClientRect();
    if (r.width < 100 || r.height < 100) return null;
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
  }

  function clickPromotionPiece(board, promoChar) {
    if (!promoChar) return;
    const piece = promoChar.toLowerCase();
    const sel = `.promotion-piece.w${piece}, .promotion-piece.b${piece}, [data-piece="w${piece}"], [data-piece="b${piece}"]`;
    const btn = (board.shadowRoot || board).querySelector(sel) || document.querySelector(sel);
    if (btn) {
      const r = btn.getBoundingClientRect();
      dispatchPointerClick(btn, r.left + r.width / 2, r.top + r.height / 2);
    }
  }

  function executeMove(move, rank) {
    const postResult = (ok, method, error = "") => {
      window.postMessage(
        { source: "CHESS_ENGINE_MOVE_RESULT", ok, move, rank, method, error },
        "*"
      );
    };

    if (!move || typeof move !== "string" || move.length < 4) {
      postResult(false, "none", "Invalid move");
      return;
    }

    const board = findMainBoard();
    if (!board) {
      postResult(false, "none", "No board");
      return;
    }

    const from = move.slice(0, 2);
    const to = move.slice(2, 4);
    const promotion = move.length >= 5 ? move[4].toLowerCase() : undefined;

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
          postResult(true, "api");
          setTimeout(() => readAndPostBoard(true), 60);
          return;
        }
      } catch (e) {}
    }

    // 2. Fallback: simulated pointer click-click on square centers
    const pFrom = getSquareCenter(board, from);
    const pTo = getSquareCenter(board, to);
    if (!pFrom || !pTo) {
      postResult(false, "click", "Square coords failed");
      return;
    }

    const fromTarget = document.elementFromPoint(pFrom.x, pFrom.y) || board;
    dispatchPointerClick(fromTarget, pFrom.x, pFrom.y);

    setTimeout(() => {
      const toTarget = document.elementFromPoint(pTo.x, pTo.y) || board;
      dispatchPointerClick(toTarget, pTo.x, pTo.y);
      if (promotion) {
        setTimeout(() => clickPromotionPiece(board, promotion), 90);
      }
      postResult(true, "click");
      setTimeout(() => readAndPostBoard(true), 120);
    }, 35);
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    if (event.data?.source === "CHESS_ENGINE_REQUEST_SCAN") {
      readAndPostBoard(true);
    } else if (event.data?.source === "CHESS_ENGINE_DO_MOVE") {
      executeMove(event.data.move, event.data.rank);
    }
  });

  setInterval(() => readAndPostBoard(false), 100);
  setTimeout(() => readAndPostBoard(true), 300);
})();
