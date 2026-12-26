import hmac
import json
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, Optional
from urllib.parse import parse_qs, urlparse


def get_lan_ip() -> str:
    """Best-effort detection of the PC's local LAN IPv4 address."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.5)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def generate_pin() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


MOBILE_HTML = r"""<!DOCTYPE html>
<html lang="th" data-theme="obsidian">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Chess Engine Remote</title>
  <style>
    :root, html[data-theme="obsidian"] {
      color-scheme: dark;
      --bg: #0d0f14; --card: #161a23; --input: #10131a; --border: #262d3d;
      --text: #f1f5f9; --sub: #94a3b8; --accent: #10b981; --accent-fg: #041a12;
      --accent-soft: rgba(16,185,129,0.16); --danger: #f43f5e; --danger-soft: rgba(244,63,94,0.16);
    }
    html[data-theme="midnight"] {
      color-scheme: dark;
      --bg: #090d16; --card: #11192a; --input: #0b111e; --border: #22304a;
      --text: #f8fafc; --sub: #94a3b8; --accent: #38bdf8; --accent-fg: #041522;
      --accent-soft: rgba(56,189,248,0.16); --danger: #fb7185; --danger-soft: rgba(251,113,133,0.16);
    }
    html[data-theme="lichess"] {
      color-scheme: dark;
      --bg: #161512; --card: #211f1b; --input: #141310; --border: #36332c;
      --text: #f5f0e6; --sub: #b3aa9c; --accent: #f59e0b; --accent-fg: #1c0e02;
      --accent-soft: rgba(245,158,11,0.18); --danger: #ef4444; --danger-soft: rgba(239,68,68,0.16);
    }
    html[data-theme="pearl"] {
      color-scheme: light;
      --bg: #f1f5f9; --card: #ffffff; --input: #f8fafc; --border: #cbd5e1;
      --text: #0f172a; --sub: #475569; --accent: #059669; --accent-fg: #ffffff;
      --accent-soft: rgba(5,150,105,0.14); --danger: #e11d48; --danger-soft: rgba(225,29,72,0.12);
    }
    * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
    body {
      background: var(--bg); color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
      padding: 14px 14px 36px; max-width: 520px; margin: 0 auto;
    }
    .hdr { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .title { font-size: 18px; font-weight: 800; }
    .sub { font-size: 12px; color: var(--sub); }
    .pill {
      font-size: 11px; font-weight: 700; padding: 5px 10px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--card); color: var(--sub);
    }
    .pill.on { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
    .pill.off { background: var(--danger-soft); border-color: var(--danger); color: var(--danger); }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 14px; margin-bottom: 12px;
    }
    .label {
      font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px;
      color: var(--sub); margin-bottom: 10px; display: flex; justify-content: space-between;
    }
    .eval-row { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
    .eval-score { font-family: monospace; font-size: 28px; font-weight: 800; color: var(--accent); }
    .eval-move {
      font-family: monospace; font-size: 20px; font-weight: 800;
      padding: 4px 10px; border-radius: 8px; background: var(--accent-soft); color: var(--text);
    }
    .meta-line { display: flex; justify-content: space-between; font-size: 12px; color: var(--sub); margin-top: 8px; font-family: monospace; }
    .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
    button {
      font-family: inherit; font-size: 14px; font-weight: 700; border-radius: 10px;
      padding: 12px; border: 1px solid var(--border); background: var(--input); color: var(--text);
      cursor: pointer;
    }
    button:active { transform: scale(0.98); }
    button.primary { background: var(--accent); color: var(--accent-fg); border-color: var(--accent); }
    button.danger { background: var(--danger-soft); color: var(--danger); border-color: var(--danger); }
    button.full { width: 100%; }
    .row {
      display: flex; justify-content: space-between; align-items: center;
      min-height: 44px; gap: 12px; border-bottom: 1px solid rgba(128,128,128,0.12);
    }
    .row:last-child { border-bottom: none; }
    .row span { font-size: 14px; font-weight: 500; }
    .sw {
      appearance: none; -webkit-appearance: none; width: 46px; height: 26px; border-radius: 999px;
      background: var(--input); border: 1px solid var(--border); position: relative; flex-shrink: 0;
    }
    .sw::before {
      content: ""; position: absolute; width: 20px; height: 20px; border-radius: 50%;
      background: var(--sub); top: 2px; left: 2px; transition: transform 0.16s ease;
    }
    .sw:checked { background: var(--accent); border-color: var(--accent); }
    .sw:checked::before { transform: translateX(20px); background: var(--accent-fg); }
    .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 8px; }
    .grid3 { display: grid; grid-template-columns: 1.2fr 1fr 1fr; gap: 8px; margin-top: 8px; }
    .field label { display: block; font-size: 11px; color: var(--sub); margin-bottom: 4px; font-weight: 600; }
    select, input[type="number"], input[type="text"], input[type="password"] {
      width: 100%; padding: 10px; border-radius: 10px; border: 1px solid var(--border);
      background: var(--input); color: var(--text); font-size: 14px; font-family: inherit;
    }
    .themes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
    .theme-btn { padding: 10px 4px; font-size: 11px; }
    .theme-btn.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }
    .slots { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .slot-btn.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }
    #authBox { margin-top: 60px; }
    #toast {
      position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%);
      background: var(--card); border: 1px solid var(--accent); color: var(--text);
      padding: 8px 16px; border-radius: 999px; font-size: 13px; font-weight: 700;
      opacity: 0; pointer-events: none; transition: opacity 0.2s ease; z-index: 99;
    }
    #toast.show { opacity: 1; }
  </style>
</head>
<body>
  <div id="authBox" class="card" style="display:none;">
    <div class="label"><span>กรอก PIN เพื่อเชื่อมต่อ</span></div>
    <div class="field">
      <label for="pinInput">PIN 6 หลัก (ดูได้ในโปรแกรม Chess Engine Studio)</label>
      <input type="text" id="pinInput" inputmode="numeric" placeholder="123456" />
    </div>
    <button class="primary full" style="margin-top:12px;" id="pinBtn">เชื่อมต่อ</button>
    <div id="authErr" style="color:var(--danger);font-size:12px;margin-top:8px;"></div>
  </div>

  <div id="app" style="display:none;">
    <div class="hdr">
      <div>
        <div class="title">♞ Engine Remote</div>
        <div class="sub" id="boardStatus">กำลังเชื่อมต่อ...</div>
      </div>
      <div id="connPill" class="pill off">Offline</div>
    </div>

    <div class="card">
      <div class="label"><span>Live Evaluation</span><span id="autoBadge">OFF</span></div>
      <div class="eval-row">
        <div class="eval-score" id="evalScore">0.00</div>
        <div class="eval-move" id="evalMove">-</div>
      </div>
      <div class="meta-line">
        <span id="evalMeta">D0 · -</span>
        <span id="clockText">Clock: --</span>
      </div>
      <div class="btn-row">
        <button id="autoToggleBtn" class="primary">เปิด Auto-Play</button>
        <button id="panicStopBtn" class="danger">หยุดฉุกเฉิน</button>
      </div>
    </div>

    <div class="card">
      <div class="label"><span>Display Overlay</span></div>
      <div class="row"><span>ลูกศรแนะนำตาเดิน</span><input type="checkbox" class="sw" id="swEnabled" /></div>
      <div class="row"><span>แถบ Eval Bar</span><input type="checkbox" class="sw" id="swEvalBar" /></div>
      <div class="row"><span>HUD Pill มุมขวาล่าง</span><input type="checkbox" class="sw" id="swBadge" /></div>
      <div class="row"><span>Quick Move (1–3)</span><input type="checkbox" class="sw" id="swQuickMove" /></div>
    </div>

    <div class="card">
      <div class="label"><span>Auto-Play Settings</span><span id="gamesText">Games: 0</span></div>
      <div class="grid2" style="margin-top:0;">
        <div class="field">
          <label>โหมดเวลา</label>
          <select id="autoMode">
            <option value="bullet">Bullet</option>
            <option value="blitz">Blitz</option>
            <option value="rapid">Rapid</option>
            <option value="fast">Fast</option>
            <option value="custom">Custom</option>
          </select>
        </div>
        <div class="field">
          <label>Min Depth</label>
          <input type="number" id="autoMinDepth" min="1" max="30" />
        </div>
      </div>
      <div class="grid2" id="customDelayRow" style="display:none;">
        <div class="field"><label>Min Delay (s)</label><input type="number" id="autoMinDelay" min="0.1" max="10" step="0.1" /></div>
        <div class="field"><label>Max Delay (s)</label><input type="number" id="autoMaxDelay" min="0.1" max="20" step="0.1" /></div>
      </div>
      <div class="field" style="margin-top:8px;">
        <label>Max CP Loss (0 = ปิดสุ่ม MultiPV)</label>
        <input type="number" id="autoMaxCpLoss" min="0" max="300" step="5" />
      </div>
      <div class="row" style="margin-top:6px;"><span>เปิดค้างข้ามเกม (Persistent)</span><input type="checkbox" class="sw" id="swPersistent" /></div>
      <div class="row"><span>เริ่มเกมใหม่อัตโนมัติ (Auto Next)</span><input type="checkbox" class="sw" id="swNextGame" /></div>
      <div class="grid3" id="nextOptsRow" style="display:none;">
        <div class="field">
          <label>ปุ่ม</label>
          <select id="autoNextType"><option value="new">New Game</option><option value="rematch">Rematch</option></select>
        </div>
        <div class="field"><label>Delay (s)</label><input type="number" id="autoNextDelay" min="1" max="30" step="0.5" /></div>
        <div class="field"><label>Max (0=∞)</label><input type="number" id="autoMaxGames" min="0" max="200" /></div>
      </div>
    </div>

    <div class="card">
      <div class="label"><span>Engine Control</span></div>
      <div class="field">
        <label>เอนจินที่ใช้งาน</label>
        <select id="engineSelect"></select>
      </div>
      <div class="grid3">
        <div class="field">
          <label>ฝั่ง</label>
          <select id="turnMode"><option value="auto">Auto</option><option value="w">White</option><option value="b">Black</option></select>
        </div>
        <div class="field"><label>Depth</label><input type="number" id="depthInput" min="1" max="35" /></div>
        <div class="field"><label>Lines</label><input type="number" id="multipvInput" min="1" max="3" /></div>
      </div>
      <div id="slotsWrap" style="margin-top:10px;display:none;">
        <div class="label" style="margin-bottom:6px;"><span>Quick Slots</span></div>
        <div class="slots" id="slotsGrid"></div>
      </div>
      <button class="primary full" style="margin-top:10px;" id="analyzeBtn">⚡ วิเคราะห์กระดานตอนนี้</button>
    </div>

    <div class="card">
      <div class="label"><span>Theme</span></div>
      <div class="themes">
        <button class="theme-btn" data-t="obsidian">Obsidian</button>
        <button class="theme-btn" data-t="midnight">Midnight</button>
        <button class="theme-btn" data-t="lichess">Walnut</button>
        <button class="theme-btn" data-t="pearl">Pearl</button>
      </div>
    </div>
  </div>

  <div id="toast"></div>

  <script>
    const params = new URLSearchParams(location.search);
    let token = params.get("token") || localStorage.getItem("ce_remote_token") || "";
    if (params.get("token")) localStorage.setItem("ce_remote_token", token);

    const $ = (id) => document.getElementById(id);
    let lastState = null;
    let pollTimer = null;

    function showToast(msg) {
      const t = $("toast");
      t.textContent = msg;
      t.classList.add("show");
      clearTimeout(showToast._tm);
      showToast._tm = setTimeout(() => t.classList.remove("show"), 1600);
    }

    function fmtClock(sec) {
      if (typeof sec !== "number" || !isFinite(sec)) return "--";
      const total = Math.max(0, Math.floor(sec));
      return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
    }

    async function apiGet() {
      const r = await fetch(`/api/state?token=${encodeURIComponent(token)}`, { cache: "no-store" });
      if (r.status === 401) throw new Error("AUTH");
      return r.json();
    }

    async function sendCmd(payload) {
      try {
        const r = await fetch(`/api/control?token=${encodeURIComponent(token)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        if (r.status === 401) { showAuth("PIN ไม่ถูกต้อง"); return; }
        showToast("ส่งคำสั่งแล้ว");
        setTimeout(poll, 220);
      } catch (e) {
        showToast("เชื่อมต่อไม่ได้");
      }
    }

    function showAuth(err = "") {
      $("app").style.display = "none";
      $("authBox").style.display = "block";
      $("authErr").textContent = err;
    }

    function isFocused(el) { return document.activeElement === el; }

    function render(st) {
      lastState = st;
      $("authBox").style.display = "none";
      $("app").style.display = "block";

      const theme = st.settings?.theme || st.ext?.prefs?.theme || "obsidian";
      document.documentElement.setAttribute("data-theme", theme);
      document.querySelectorAll(".theme-btn").forEach((b) => b.classList.toggle("active", b.dataset.t === theme));

      const extConn = !!st.ext_connected;
      const pill = $("connPill");
      pill.textContent = extConn ? "Connected" : "No Tab";
      pill.className = extConn ? "pill on" : "pill off";

      const ext = st.ext || {};
      const prefs = ext.prefs || {};
      $("boardStatus").textContent = ext.boardStatus || (extConn ? "เชื่อมต่อส่วนขยายแล้ว" : "เปิด Chess.com บน PC");

      const top = (ext.lines || [])[0] || (st.last_analysis || null);
      if (top) {
        const score = top.score_type === "mate" ? `M${top.score}` : `${top.score >= 0 ? "+" : ""}${(top.score / 100).toFixed(2)}`;
        $("evalScore").textContent = score;
        $("evalMove").textContent = top.move || "-";
        $("evalMeta").textContent = `D${top.depth || 0} · ${st.active_engine_name || "-"}`;
      }

      $("clockText").textContent = `Clock: ${fmtClock(ext.clockSec)}`;
      const lim = prefs.autoMaxGames || 0;
      $("gamesText").textContent = lim > 0 ? `Games: ${ext.gamesPlayedCount || 0}/${lim}` : `Games: ${ext.gamesPlayedCount || 0}`;

      const autoOn = !!prefs.autoPlay;
      $("autoBadge").textContent = ext.autoState || (autoOn ? "WAITING" : "OFF");
      const atBtn = $("autoToggleBtn");
      atBtn.textContent = autoOn ? "ปิด Auto-Play" : "เปิด Auto-Play";
      atBtn.className = autoOn ? "danger" : "primary";

      $("swEnabled").checked = prefs.enabled !== false;
      $("swEvalBar").checked = prefs.showEvalBar !== false;
      $("swBadge").checked = prefs.showBadge !== false;
      $("swQuickMove").checked = !!prefs.quickMove;
      $("swPersistent").checked = !!prefs.autoPlayPersistent;
      $("swNextGame").checked = !!prefs.autoNextGame;

      if (!isFocused($("autoMode"))) $("autoMode").value = prefs.autoPlayMode || "blitz";
      if (!isFocused($("autoMinDepth"))) $("autoMinDepth").value = prefs.autoPlayMinDepth || 10;
      if (!isFocused($("autoMinDelay")) && typeof prefs.autoPlayMinDelay === "number") $("autoMinDelay").value = (prefs.autoPlayMinDelay / 1000).toFixed(1);
      if (!isFocused($("autoMaxDelay")) && typeof prefs.autoPlayMaxDelay === "number") $("autoMaxDelay").value = (prefs.autoPlayMaxDelay / 1000).toFixed(1);
      if (!isFocused($("autoMaxCpLoss")) && typeof prefs.autoPlayMaxCpLoss === "number") $("autoMaxCpLoss").value = prefs.autoPlayMaxCpLoss;
      if (!isFocused($("autoNextType"))) $("autoNextType").value = prefs.autoNextType || "new";
      if (!isFocused($("autoNextDelay")) && typeof prefs.autoNextDelay === "number") $("autoNextDelay").value = (prefs.autoNextDelay / 1000).toFixed(1);
      if (!isFocused($("autoMaxGames")) && typeof prefs.autoMaxGames === "number") $("autoMaxGames").value = prefs.autoMaxGames;

      $("customDelayRow").style.display = $("autoMode").value === "custom" ? "grid" : "none";
      $("nextOptsRow").style.display = $("swNextGame").checked ? "grid" : "none";

      if (!isFocused($("turnMode"))) $("turnMode").value = prefs.turnMode || "auto";
      if (!isFocused($("depthInput")) && st.settings?.depth) $("depthInput").value = st.settings.depth;
      if (!isFocused($("multipvInput")) && st.settings?.multipv) $("multipvInput").value = st.settings.multipv;

      const engSel = $("engineSelect");
      if (!isFocused(engSel)) {
        const engines = st.engines || [];
        engSel.textContent = "";
        engines.forEach((e) => {
          const o = document.createElement("option");
          o.value = e.id;
          o.textContent = e.elo ? `${e.name} (${e.elo})` : e.name;
          if (e.id === st.active_engine_id) o.selected = true;
          engSel.appendChild(o);
        });
      }

      const assigned = (st.keybinds || []).filter((k) => k.engine_id && (st.engines || []).some((e) => e.id === k.engine_id));
      const sw = $("slotsWrap");
      const sg = $("slotsGrid");
      if (assigned.length === 0) {
        sw.style.display = "none";
      } else {
        sw.style.display = "block";
        sg.textContent = "";
        assigned.forEach((k) => {
          const eng = st.engines.find((e) => e.id === k.engine_id);
          const b = document.createElement("button");
          b.className = "slot-btn" + (eng.id === st.active_engine_id ? " active" : "");
          b.textContent = eng.name;
          b.onclick = () => sendCmd({ type: "select_engine", engine_id: eng.id, slot: k.slot, key: k.key || "" });
          sg.appendChild(b);
        });
      }
    }

    async function poll() {
      if (!token) { showAuth(); return; }
      try {
        const st = await apiGet();
        render(st);
      } catch (e) {
        if (e.message === "AUTH") showAuth("PIN ไม่ถูกต้องหรือหมดอายุ");
      }
    }

    function sendPrefs(extra = {}) {
      const minSec = Math.max(0.1, Math.min(10, parseFloat($("autoMinDelay").value) || 0.6));
      const maxSec = Math.max(minSec, Math.min(20, parseFloat($("autoMaxDelay").value) || 1.8));
      const nextSec = Math.max(1, Math.min(30, parseFloat($("autoNextDelay").value) || 3.0));
      sendCmd({
        type: "update_prefs",
        prefs: {
          enabled: $("swEnabled").checked,
          showEvalBar: $("swEvalBar").checked,
          showBadge: $("swBadge").checked,
          quickMove: $("swQuickMove").checked,
          autoPlayPersistent: $("swPersistent").checked,
          autoNextGame: $("swNextGame").checked,
          autoPlayMode: $("autoMode").value,
          autoPlayMinDepth: Math.max(1, Math.min(30, parseInt($("autoMinDepth").value, 10) || 10)),
          autoPlayMinDelay: Math.round(minSec * 1000),
          autoPlayMaxDelay: Math.round(maxSec * 1000),
          autoPlayMaxCpLoss: Math.max(0, Math.min(300, parseInt($("autoMaxCpLoss").value, 10) || 0)),
          autoNextType: $("autoNextType").value,
          autoNextDelay: Math.round(nextSec * 1000),
          autoMaxGames: Math.max(0, Math.min(200, parseInt($("autoMaxGames").value, 10) || 0)),
          turnMode: $("turnMode").value,
          ...extra
        }
      });
    }

    $("pinBtn").onclick = () => {
      token = $("pinInput").value.trim();
      localStorage.setItem("ce_remote_token", token);
      poll();
    };
    $("autoToggleBtn").onclick = () => {
      const cur = !!lastState?.ext?.prefs?.autoPlay;
      sendCmd({ type: "set_auto_play", enabled: !cur });
    };
    $("panicStopBtn").onclick = () => sendCmd({ type: "stop_auto_play" });
    $("analyzeBtn").onclick = () => sendCmd({ type: "force_analyze" });
    ["swEnabled","swEvalBar","swBadge","swQuickMove","swPersistent","swNextGame","autoMode","autoMinDepth","autoMinDelay","autoMaxDelay","autoMaxCpLoss","autoNextType","autoNextDelay","autoMaxGames","turnMode"].forEach((id) => {
      $(id).addEventListener("change", () => sendPrefs());
    });
    $("engineSelect").addEventListener("change", () => {
      if ($("engineSelect").value) sendCmd({ type: "select_engine", engine_id: $("engineSelect").value });
    });
    const sendEngineSettings = () => sendCmd({
      type: "update_settings",
      depth: Math.max(1, Math.min(35, parseInt($("depthInput").value, 10) || 16)),
      multipv: Math.max(1, Math.min(3, parseInt($("multipvInput").value, 10) || 2))
    });
    $("depthInput").addEventListener("change", sendEngineSettings);
    $("multipvInput").addEventListener("change", sendEngineSettings);
    document.querySelectorAll(".theme-btn").forEach((b) => {
      b.onclick = () => sendCmd({ type: "update_settings", theme: b.dataset.t });
    });

    poll();
    pollTimer = setInterval(() => { if (!document.hidden && token) poll(); }, 1200);
    document.addEventListener("visibilitychange", () => { if (!document.hidden && token) poll(); });
  </script>
</body>
</html>
"""


class MobileRemoteServer:
    """Lightweight LAN HTTP server so a phone on the same Wi-Fi can control extension settings."""

    def __init__(
        self,
        port: int = 8766,
        pin: str = "",
        get_state: Optional[Callable[[], Dict[str, Any]]] = None,
        on_command: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
        on_log: Optional[Callable[[str], None]] = None,
    ):
        self.port = int(port)
        self.pin = pin or generate_pin()
        self.get_state = get_state or (lambda: {})
        self.on_command = on_command or (lambda _data: {"ok": False})
        self.on_log = on_log or (lambda _msg: None)
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def get_url(self) -> str:
        return f"http://{get_lan_ip()}:{self.port}/?token={self.pin}"

    def regenerate_pin(self) -> str:
        self.pin = generate_pin()
        return self.pin

    def _is_authorized(self, handler: BaseHTTPRequestHandler, query: Dict[str, Any]) -> bool:
        provided = (query.get("token") or [""])[0]
        if not provided:
            provided = handler.headers.get("X-Remote-Token", "")
        if not provided:
            return False
        return hmac.compare_digest(str(provided), str(self.pin))

    def start(self) -> bool:
        if self._httpd is not None:
            return True
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any):
                return

            def _send_json(self, code: int, payload: Dict[str, Any]):
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if parsed.path in ("/", "/index.html"):
                    raw = MOBILE_HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if parsed.path == "/api/state":
                    if not parent._is_authorized(self, query):
                        self._send_json(401, {"error": "unauthorized"})
                        return
                    self._send_json(200, parent.get_state())
                    return

                self._send_json(404, {"error": "not_found"})

            def do_POST(self):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if parsed.path != "/api/control":
                    self._send_json(404, {"error": "not_found"})
                    return
                if not parent._is_authorized(self, query):
                    self._send_json(401, {"error": "unauthorized"})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    body = self.rfile.read(min(length, 65536))
                    data = json.loads(body.decode("utf-8"))
                except Exception:
                    self._send_json(400, {"error": "invalid_json"})
                    return
                res = parent.on_command(data)
                self._send_json(200, res if isinstance(res, dict) else {"ok": True})

        try:
            self._httpd = ThreadingHTTPServer(("0.0.0.0", self.port), Handler)
            self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
            self._thread.start()
            self.on_log(f"Mobile Remote active on {self.get_url()}")
            return True
        except Exception as e:
            self._httpd = None
            self.on_log(f"Failed to start Mobile Remote: {e}")
            return False

    def stop(self):
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
            self._thread = None
            self.on_log("Mobile Remote stopped.")
