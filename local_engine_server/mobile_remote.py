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
    :root,
    html[data-theme="obsidian"] {
      color-scheme: dark;
      --bg-app: #0d0f14;
      --bg-card: #161a23;
      --bg-input: #10131a;
      --bg-hover: #1f2533;
      --border: #262d3d;
      --border-strong: #39445b;
      --text-main: #f1f5f9;
      --text-sub: #94a3b8;
      --text-muted: #76859e;
      --accent: #10b981;
      --accent-hover: #059669;
      --accent-fg: #041a12;
      --accent-soft: rgba(16, 185, 129, 0.14);
      --accent-border: rgba(16, 185, 129, 0.38);
      --accent-text: #34d399;
      --secondary: #22d3ee;
      --danger-soft: rgba(244, 63, 94, 0.15);
      --danger-border: rgba(244, 63, 94, 0.35);
      --danger-text: #fb7185;
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.32);
    }
    html[data-theme="midnight"] {
      color-scheme: dark;
      --bg-app: #090d16;
      --bg-card: #11192a;
      --bg-input: #0b111e;
      --bg-hover: #1a253d;
      --border: #22304a;
      --border-strong: #33486e;
      --text-main: #f8fafc;
      --text-sub: #94a3b8;
      --text-muted: #7689a6;
      --accent: #38bdf8;
      --accent-hover: #0ea5e9;
      --accent-fg: #041522;
      --accent-soft: rgba(56, 189, 248, 0.14);
      --accent-border: rgba(56, 189, 248, 0.38);
      --accent-text: #7dd3fc;
      --secondary: #818cf8;
      --danger-soft: rgba(251, 113, 133, 0.15);
      --danger-border: rgba(251, 113, 133, 0.35);
      --danger-text: #fda4af;
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.38);
    }
    html[data-theme="lichess"] {
      color-scheme: dark;
      --bg-app: #161512;
      --bg-card: #211f1b;
      --bg-input: #141310;
      --bg-hover: #2c2924;
      --border: #36332c;
      --border-strong: #4d473d;
      --text-main: #f5f0e6;
      --text-sub: #b3aa9c;
      --text-muted: #8c8274;
      --accent: #d97706;
      --accent-hover: #b45309;
      --accent-fg: #1c0e02;
      --accent-soft: rgba(217, 119, 6, 0.16);
      --accent-border: rgba(245, 158, 11, 0.38);
      --accent-text: #fbbf24;
      --secondary: #84cc16;
      --danger-soft: rgba(239, 68, 68, 0.16);
      --danger-border: rgba(239, 68, 68, 0.35);
      --danger-text: #f87171;
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.36);
    }
    html[data-theme="pearl"] {
      color-scheme: light;
      --bg-app: #f1f5f9;
      --bg-card: #ffffff;
      --bg-input: #f8fafc;
      --bg-hover: #e2e8f0;
      --border: #cbd5e1;
      --border-strong: #94a3b8;
      --text-main: #0f172a;
      --text-sub: #475569;
      --text-muted: #64748b;
      --accent: #059669;
      --accent-hover: #047857;
      --accent-fg: #ffffff;
      --accent-soft: rgba(5, 150, 105, 0.11);
      --accent-border: rgba(5, 150, 105, 0.36);
      --accent-text: #047857;
      --secondary: #0284c7;
      --danger-soft: rgba(225, 29, 72, 0.1);
      --danger-border: rgba(225, 29, 72, 0.32);
      --danger-text: #be123c;
      --shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }

    body {
      background: var(--bg-app);
      color: var(--text-main);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
      font-size: 13px;
      padding: 14px 14px 36px;
      max-width: 520px;
      margin: 0 auto;
      accent-color: var(--accent);
      transition: background 0.2s ease, color 0.2s ease;
    }

    /* Header */
    .header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 12px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }
    .brand-icon {
      width: 34px;
      height: 34px;
      border-radius: 9px;
      background: var(--accent-soft);
      border: 1px solid var(--accent-border);
      display: grid;
      place-items: center;
      color: var(--accent-text);
      font-size: 19px;
      flex-shrink: 0;
    }
    .brand-text {
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .title {
      font-weight: 700;
      font-size: 15px;
      line-height: 1.15;
      color: var(--text-main);
      letter-spacing: -0.1px;
    }
    .subtitle {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .status {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      padding: 4px 10px;
      border-radius: 999px;
      font-weight: 600;
      white-space: nowrap;
      border: 1px solid transparent;
      flex-shrink: 0;
    }
    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: currentColor;
    }
    .status.online {
      background: var(--accent-soft);
      color: var(--accent-text);
      border-color: var(--accent-border);
    }
    .status.offline {
      background: var(--danger-soft);
      color: var(--danger-text);
      border-color: var(--danger-border);
    }

    /* Cards */
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 13px;
      margin-bottom: 10px;
      box-shadow: var(--shadow);
    }
    .card-label {
      font-size: 10.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.65px;
      color: var(--text-muted);
      margin-bottom: 9px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }

    /* Rows & Switches */
    .row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      min-height: 36px;
    }
    .row + .row { margin-top: 6px; }
    .row-label {
      font-size: 13px;
      color: var(--text-main);
      cursor: pointer;
    }
    .switch {
      appearance: none;
      -webkit-appearance: none;
      position: relative;
      width: 40px;
      height: 22px;
      border-radius: 999px;
      background: var(--bg-input);
      border: 1px solid var(--border-strong);
      cursor: pointer;
      flex-shrink: 0;
      transition: background 0.18s ease, border-color 0.18s ease;
    }
    .switch::before {
      content: "";
      position: absolute;
      top: 2px;
      left: 2px;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      background: var(--text-sub);
      transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), background 0.18s ease;
    }
    .switch:checked {
      background: var(--accent);
      border-color: var(--accent);
    }
    .switch:checked::before {
      transform: translateX(18px);
      background: var(--accent-fg);
    }

    /* Inputs & Grids */
    .field-stack {
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .field-stack label {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-sub);
    }
    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 8px;
    }
    .grid-3 {
      display: grid;
      grid-template-columns: 1.35fr 0.85fr 0.85fr;
      gap: 8px;
      margin-top: 8px;
    }
    select,
    input[type="number"],
    input[type="text"] {
      width: 100%;
      background: var(--bg-input);
      color: var(--text-main);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
      font-size: 13px;
      font-family: inherit;
      transition: border-color 0.15s ease;
    }
    select:hover,
    input[type="number"]:hover,
    input[type="text"]:hover {
      border-color: var(--border-strong);
    }
    input[type="number"] {
      text-align: center;
      font-variant-numeric: tabular-nums;
    }
    .switch:focus-visible,
    select:focus-visible,
    input:focus-visible,
    button:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    /* Buttons */
    button {
      font-family: inherit;
      font-size: 13px;
      font-weight: 700;
      border-radius: 8px;
      padding: 9px 12px;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--text-main);
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.08s ease;
    }
    button:hover { background: var(--bg-hover); border-color: var(--border-strong); }
    button:active { transform: scale(0.985); }
    button.primary {
      background: var(--accent);
      color: var(--accent-fg);
      border-color: var(--accent);
    }
    button.primary:hover { background: var(--accent-hover); border-color: var(--accent-hover); }
    button.danger {
      background: var(--danger-soft);
      color: var(--danger-text);
      border-color: var(--danger-border);
    }
    button.full { width: 100%; }
    .btn-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 10px;
    }

    /* State Chips & Auto-Play / Scheduler */
    .auto-state-chip {
      font-family: 'Consolas', monospace;
      font-size: 10px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      color: var(--text-muted);
      background: var(--bg-input);
    }
    .auto-state-chip.is-on {
      color: var(--accent-text);
      border-color: var(--accent-border);
      background: var(--accent-soft);
    }
    .auto-state-chip.is-warn {
      color: var(--danger-text);
      border-color: var(--danger-border);
      background: var(--danger-soft);
    }
    .auto-note {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 5px;
      line-height: 1.35;
    }
    .auto-options {
      margin-top: 9px;
      padding-top: 9px;
      border-top: 1px solid var(--border);
      transition: opacity 0.15s ease;
    }
    .auto-options.is-disabled { opacity: 0.55; }
    .auto-divider {
      height: 1px;
      background: var(--border);
      margin: 9px 0;
    }
    .auto-sub {
      margin-top: 8px;
      padding: 8px 9px;
      border-radius: 8px;
      background: var(--bg-input);
      border: 1px solid var(--border);
    }
    .auto-meta-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 7px;
      font-family: 'Consolas', monospace;
    }

    /* Scheduler Presets, Chips & Mini Actions */
    .sched-preset-row {
      display: flex;
      gap: 6px;
      margin-top: 6px;
    }
    .sched-preset-btn {
      flex: 1;
      padding: 6px 0;
      font-size: 11px;
      font-weight: 700;
      font-family: 'Consolas', monospace;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--text-sub);
    }
    .sched-preset-btn.active {
      border-color: var(--accent-border);
      background: var(--accent-soft);
      color: var(--accent-text);
    }
    .sched-preview {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 8px;
      padding: 6px 8px;
      border-radius: 7px;
      background: var(--bg-input);
      border: 1px solid var(--border);
      min-height: 28px;
      align-items: center;
    }
    .sched-chip {
      font-family: 'Consolas', monospace;
      font-size: 10.5px;
      font-weight: 700;
      min-width: 20px;
      text-align: center;
      padding: 2px 4px;
      border-radius: 4px;
      border: 1px solid transparent;
    }
    .sched-chip.is-w {
      background: var(--accent-soft);
      color: var(--accent-text);
      border-color: var(--accent-border);
    }
    .sched-chip.is-l {
      background: var(--danger-soft);
      color: var(--danger-text);
      border-color: var(--danger-border);
    }
    .sched-chip.is-next {
      outline: 1.5px solid var(--text-main);
      outline-offset: 0;
    }
    .sched-actions {
      display: flex;
      gap: 5px;
      margin-top: 8px;
    }
    .sched-mini-btn {
      flex: 1;
      padding: 7px 4px;
      min-height: 32px;
      font-size: 11px;
      font-weight: 700;
      border-radius: 7px;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--text-main);
    }
    .sched-mini-btn.is-w {
      color: var(--accent-text);
      border-color: var(--accent-border);
    }
    .sched-mini-btn.is-l {
      color: var(--danger-text);
      border-color: var(--danger-border);
    }

    /* Quick Slot Keybind Pills */
    .slots-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 7px;
    }
    .slot-btn {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      padding: 9px 10px;
      background: var(--bg-input);
      border: 1px solid var(--border);
      border-radius: 8px;
      color: var(--text-main);
      font-size: 12px;
      min-width: 0;
    }
    .slot-btn.active {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent-text);
    }
    .slot-name {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-weight: 600;
    }
    .slot-key {
      font-family: 'Consolas', monospace;
      font-size: 10px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
      background: var(--bg-card);
      border: 1px solid var(--border-strong);
      color: var(--text-sub);
      flex-shrink: 0;
    }
    .slot-btn.active .slot-key {
      border-color: var(--accent-border);
      color: var(--accent-text);
    }

    /* Theme Swatch Selector */
    .theme-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 7px;
    }
    .theme-btn {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 5px;
      padding: 8px 4px;
      background: var(--bg-input);
      border: 1px solid var(--border);
      border-radius: 8px;
      color: var(--text-sub);
      font-size: 10.5px;
      font-weight: 600;
    }
    .theme-btn.active {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent-text);
    }
    .swatch {
      width: 22px;
      height: 11px;
      border-radius: 999px;
      border: 1px solid rgba(255, 255, 255, 0.2);
    }
    .swatch-obsidian { background: linear-gradient(90deg, #0d0f14 45%, #10b981 45%); }
    .swatch-midnight { background: linear-gradient(90deg, #090d16 45%, #38bdf8 45%); }
    .swatch-lichess  { background: linear-gradient(90deg, #161512 45%, #d97706 45%); }
    .swatch-pearl    { background: linear-gradient(90deg, #f1f5f9 45%, #059669 45%); border-color: rgba(15, 23, 42, 0.2); }

    /* Live Evaluation Bar */
    .eval-row { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
    .eval-score { font-family: 'Consolas', monospace; font-size: 26px; font-weight: 800; color: var(--accent-text); }
    .eval-score.neg { color: var(--danger-text); }
    .eval-score.eq { color: var(--text-main); }
    .eval-move {
      font-family: 'Consolas', monospace;
      font-size: 18px;
      font-weight: 800;
      padding: 4px 10px;
      border-radius: 8px;
      background: var(--accent-soft);
      border: 1px solid var(--accent-border);
      color: var(--text-main);
    }
    .eval-bar-wrap { margin-top: 9px; }
    .eval-bar-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--text-sub);
      margin-bottom: 5px;
      gap: 8px;
    }
    .eval-src {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-family: 'Consolas', monospace;
      font-weight: 700;
      font-size: 10.5px;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--text-sub);
    }
    .eval-src.verified { border-color: var(--accent-border); background: var(--accent-soft); color: var(--accent-text); }
    .eval-src.analyzing { border-color: var(--border-strong); color: var(--text-main); }
    .eval-src.fallback { border-color: rgba(245,158,11,0.5); color: #f59e0b; }
    .eval-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
    .eval-src.analyzing .eval-dot { animation: evalPulse 0.9s infinite ease-in-out; }
    @keyframes evalPulse { 0%, 100% { opacity: 0.3; } 50% { opacity: 1; } }
    .eval-flip-btn {
      font-size: 10.5px;
      padding: 3px 9px;
      border-radius: 999px;
      font-weight: 700;
      background: var(--bg-input);
      border: 1px solid var(--border);
      color: var(--text-sub);
      line-height: 1.4;
    }
    .eval-bar {
      position: relative;
      width: 100%;
      height: 22px;
      border-radius: 8px;
      overflow: hidden;
      background: #1b1b1b;
      border: 1px solid var(--border);
      display: flex;
      align-items: center;
      transition: opacity 0.2s ease;
    }
    .eval-bar.is-stale { opacity: 0.72; }
    .eval-bar-white {
      height: 100%;
      width: 50%;
      background: #f8fafc;
      transition: width 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .eval-bar.flipped { flex-direction: row-reverse; }
    .eval-bar-mid {
      position: absolute;
      left: 50%;
      top: 0;
      bottom: 0;
      width: 2px;
      transform: translateX(-50%);
      background: rgba(148,163,184,0.65);
      pointer-events: none;
    }
    .eval-bar-labels {
      position: absolute;
      inset: 0;
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 0 6px;
      pointer-events: none;
      font-family: 'Consolas', monospace;
      font-size: 10px;
      font-weight: 800;
    }
    .eval-bar-labels span { padding: 1px 5px; border-radius: 4px; line-height: 1.25; }
    .eval-bar-lbl-w { color: #0f172a; background: rgba(248,250,252,0.88); }
    .eval-bar-lbl-b { color: #f8fafc; background: rgba(15,23,42,0.78); }
    .eval-bar.flipped .eval-bar-lbl-w { color: #f8fafc; background: rgba(15,23,42,0.78); }
    .eval-bar.flipped .eval-bar-lbl-b { color: #0f172a; background: rgba(248,250,252,0.88); }
    .eval-bar-caption {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: var(--text-sub);
      margin-top: 5px;
      font-family: 'Consolas', monospace;
    }
    .eval-gap-warn { color: #f59e0b; font-weight: 700; }
    .meta-line {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 7px;
      font-family: 'Consolas', monospace;
      gap: 8px;
    }

    /* Top Engine Lines */
    .moves-box {
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-height: 44px;
    }
    .move-empty {
      font-size: 12px;
      color: var(--text-sub);
      padding: 4px 0;
    }
    .move-empty.status-note { color: var(--secondary); }
    .move-item {
      display: grid;
      grid-template-columns: 26px 1fr auto auto;
      align-items: center;
      gap: 8px;
      padding: 7px 9px;
      border-radius: 8px;
      background: var(--bg-input);
      border: 1px solid var(--border);
      font-size: 12.5px;
      font-variant-numeric: tabular-nums;
    }
    .move-rank {
      font-size: 10.5px;
      font-weight: 700;
      text-align: center;
      color: var(--text-muted);
    }
    .move-item.is-top {
      border-color: var(--accent-border);
      background: var(--accent-soft);
    }
    .move-item.is-top .move-rank { color: var(--accent-text); }
    .move-san {
      font-family: 'Consolas', 'Segoe UI', monospace;
      font-weight: 700;
      color: var(--text-main);
    }
    .move-score {
      font-family: 'Consolas', 'Segoe UI', monospace;
      font-weight: 700;
      color: var(--accent-text);
      font-size: 12px;
    }
    .move-depth {
      font-size: 10.5px;
      color: var(--text-muted);
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 5px;
      padding: 1px 6px;
    }

    .hint {
      font-size: 11px;
      color: var(--text-muted);
      text-align: center;
      line-height: 1.4;
      margin-top: 6px;
    }

    #authBox { margin-top: 60px; }
    #toast {
      position: fixed;
      bottom: 18px;
      left: 50%;
      transform: translateX(-50%);
      background: var(--bg-card);
      border: 1px solid var(--accent);
      color: var(--text-main);
      padding: 8px 16px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 700;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s ease;
      z-index: 99;
      box-shadow: var(--shadow);
    }
    #toast.show { opacity: 1; }
  </style>
</head>
<body>
  <div id="authBox" class="card" style="display:none;">
    <div class="card-label"><span>กรอก PIN เพื่อเชื่อมต่อ</span></div>
    <div class="field-stack">
      <label for="pinInput">PIN 6 หลัก (ดูได้ในโปรแกรม Chess Engine Studio)</label>
      <input type="text" id="pinInput" inputmode="numeric" placeholder="123456" />
    </div>
    <button type="button" class="primary full" style="margin-top:12px;" id="pinBtn">เชื่อมต่อ</button>
    <div id="authErr" style="color:var(--danger-text);font-size:12px;margin-top:8px;"></div>
  </div>

  <div id="app" style="display:none;">
    <header class="header">
      <div class="brand">
        <div class="brand-icon" aria-hidden="true">♞</div>
        <div class="brand-text">
          <span class="title">Chess Engine Studio</span>
          <span class="subtitle" id="boardStatus">กำลังเชื่อมต่อ...</span>
        </div>
      </div>
      <span id="connPill" class="status offline" role="status" aria-live="polite">
        <span class="status-dot" aria-hidden="true"></span>
        <span id="connText">Offline</span>
      </span>
    </header>

    <section class="card" aria-label="การแสดงผลบนกระดาน">
      <div class="card-label"><span>Display Overlay</span></div>
      <div class="row">
        <label class="row-label" for="swEnabled">ลูกศรแนะนำตาเดิน</label>
        <input type="checkbox" role="switch" class="switch" id="swEnabled" />
      </div>
      <div class="row">
        <label class="row-label" for="swEvalBar">แถบวัดความได้เปรียบ (Eval Bar)</label>
        <input type="checkbox" role="switch" class="switch" id="swEvalBar" />
      </div>
      <div class="row">
        <label class="row-label" for="swBadge">ป้ายคะแนนมุมขวาล่าง (HUD Pill)</label>
        <input type="checkbox" role="switch" class="switch" id="swBadge" />
      </div>
      <div class="row">
        <label class="row-label" for="swQuickMove">เดินไวด้วยปุ่ม 1–3 (Quick Move)</label>
        <input type="checkbox" role="switch" class="switch" id="swQuickMove" />
      </div>
    </section>

    <section class="card" aria-label="เล่นอัตโนมัติ">
      <div class="card-label">
        <span>Auto-Play (Bot / Practice)</span>
        <span id="autoStateChip" class="auto-state-chip">OFF</span>
      </div>
      <div class="row">
        <label class="row-label" for="swAutoPlay">เปิดเล่นอัตโนมัติ (Auto-Play)</label>
        <input type="checkbox" role="switch" class="switch" id="swAutoPlay" />
      </div>
      <div class="auto-note">
        ใช้กับบอท / โหมดฝึกซ้อมเท่านั้น · กด <b>Esc</b> หยุดฉุกเฉิน · <b>Alt+A</b> สลับ
      </div>
      <div class="btn-row">
        <button type="button" id="autoToggleBtn" class="primary">เปิด Auto-Play</button>
        <button type="button" id="panicStopBtn" class="danger">หยุดฉุกเฉิน</button>
      </div>
      <div class="auto-options is-disabled" id="autoOptionsBox">
        <div class="grid-2" style="margin-top:0;">
          <div class="field-stack">
            <label for="autoMode">โหมดเวลา (Time Profile)</label>
            <select id="autoMode">
              <option value="bullet">Bullet (เร็ว)</option>
              <option value="blitz">Blitz (สมดุล)</option>
              <option value="rapid">Rapid (คิดนาน)</option>
              <option value="fast">Fast (ทดสอบ)</option>
              <option value="custom">Custom</option>
            </select>
          </div>
          <div class="field-stack">
            <label for="autoMinDepth">Min Depth</label>
            <input type="number" id="autoMinDepth" min="1" max="30" />
          </div>
        </div>
        <div class="grid-2" id="customDelayRow" style="display:none;">
          <div class="field-stack">
            <label for="autoMinDelay">Min Delay (s)</label>
            <input type="number" id="autoMinDelay" min="0.1" max="10" step="0.1" />
          </div>
          <div class="field-stack">
            <label for="autoMaxDelay">Max Delay (s)</label>
            <input type="number" id="autoMaxDelay" min="0.1" max="20" step="0.1" />
          </div>
        </div>
        <div class="field-stack" id="autoCpLossWrap" style="margin-top:8px;">
          <label for="autoMaxCpLoss">Max CP Loss (MultiPV สุ่มตาใกล้เคียง, 0=ปิด)</label>
          <input type="number" id="autoMaxCpLoss" min="0" max="300" step="5" />
        </div>

        <div class="auto-divider"></div>

        <div class="row">
          <label class="row-label" for="swPersistent">เปิดค้างข้ามเกม (Persistent)</label>
          <input type="checkbox" role="switch" class="switch" id="swPersistent" />
        </div>
        <div class="row">
          <label class="row-label" for="swNextGame">เริ่มเกมต่อไปอัตโนมัติ (Auto Next)</label>
          <input type="checkbox" role="switch" class="switch" id="swNextGame" />
        </div>

        <div class="auto-sub" id="nextOptsRow" style="display:none;">
          <div class="grid-3" style="margin-top:0;">
            <div class="field-stack">
              <label for="autoNextType">ปุ่มเริ่มใหม่</label>
              <select id="autoNextType">
                <option value="new">New Game</option>
                <option value="rematch">Rematch</option>
              </select>
            </div>
            <div class="field-stack">
              <label for="autoNextDelay">Delay (s)</label>
              <input type="number" id="autoNextDelay" min="1" max="30" step="0.5" />
            </div>
            <div class="field-stack">
              <label for="autoMaxGames">Max (0=∞)</label>
              <input type="number" id="autoMaxGames" min="0" max="10000" />
            </div>
          </div>
        </div>

        <div class="auto-meta-row">
          <span id="clockText">Clock: --</span>
          <span id="gamesText">Games: 0</span>
        </div>
      </div>
    </section>

    <section class="card" aria-label="สลับเอนจินชนะ-แพ้">
      <div class="card-label">
        <span>Win / Loss Scheduler</span>
        <span id="schedStateChip" class="auto-state-chip">OFF</span>
      </div>
      <div class="row">
        <label class="row-label" for="toggleScheduler">เปิดสลับเอนจิน ชนะ / แพ้</label>
        <input type="checkbox" role="switch" class="switch" id="toggleScheduler" />
      </div>
      <div class="auto-options is-disabled" id="schedOptionsBox">
        <div class="grid-2" style="margin-top:0;">
          <div class="field-stack">
            <label for="schedTotal">Total (เกม)</label>
            <input type="number" id="schedTotal" min="1" max="10000" value="100" />
          </div>
          <div class="field-stack">
            <label for="schedWinRate">Win Rate (%)</label>
            <input type="number" id="schedWinRate" min="0" max="100" value="50" />
          </div>
        </div>
        <div class="sched-preset-row" role="group" aria-label="Win rate presets">
          <button type="button" class="sched-preset-btn" data-rate-preset="50">50%</button>
          <button type="button" class="sched-preset-btn" data-rate-preset="60">60%</button>
          <button type="button" class="sched-preset-btn" data-rate-preset="70">70%</button>
          <button type="button" class="sched-preset-btn" data-rate-preset="80">80%</button>
        </div>
        <div class="grid-2" style="margin-top:7px;">
          <div class="field-stack">
            <label for="schedTargetWins">Wins (เป้าชนะ)</label>
            <input type="number" id="schedTargetWins" min="0" max="10000" value="50" />
          </div>
          <div class="field-stack">
            <label for="schedTargetLosses">Losses (เป้าแพ้)</label>
            <input type="number" id="schedTargetLosses" min="0" max="10000" value="50" />
          </div>
        </div>
        <div class="field-stack" style="margin-top:8px;">
          <label for="schedPattern">รูปแบบการสลับ</label>
          <select id="schedPattern">
            <option value="natural_streaks">Natural Streaks (สุ่มเป็นช่วงสมจริง)</option>
            <option value="weighted_spread">Weighted Spread (กระจายตามสัดส่วน)</option>
            <option value="block_shuffled">Block Shuffled (สุ่มในบล็อก 4–6 เกม)</option>
            <option value="strict_alternating">Strict Alternating (สลับ W-L)</option>
          </select>
        </div>
        <div class="sched-preview" id="schedPreview" aria-label="คิวเกมถัดไป"></div>
        <div class="grid-2" style="margin-top:8px;">
          <div class="field-stack">
            <label for="schedWinEngine">Win Engine</label>
            <select id="schedWinEngine">
              <option value="">-- เลือก --</option>
            </select>
          </div>
          <div class="field-stack">
            <label for="schedLoseEngine">Lose Engine</label>
            <select id="schedLoseEngine">
              <option value="">-- เลือก --</option>
            </select>
          </div>
        </div>
        <div class="auto-meta-row">
          <span id="schedProgressText">0/100 · W:0 L:0 D:0</span>
          <span id="schedTargetSummary">50W/50L (50%)</span>
        </div>
        <div class="sched-actions">
          <button type="button" id="schedAddWinBtn" class="sched-mini-btn is-w" title="บันทึกชนะ (+1) และสลับตาถัดไป">+W</button>
          <button type="button" id="schedAddLossBtn" class="sched-mini-btn is-l" title="บันทึกแพ้ (+1) และสลับตาถัดไป">+L</button>
          <button type="button" id="schedAddDrawBtn" class="sched-mini-btn" title="บันทึกเสมอ (+1)">+D</button>
          <button type="button" id="schedShuffleBtn" class="sched-mini-btn" title="สุ่มลำดับคิวที่เหลือใหม่">Shuffle</button>
          <button type="button" id="schedResetBtn" class="sched-mini-btn" title="รีเซ็ตตัวนับเป็น 0">Reset</button>
        </div>
      </div>
    </section>

    <section class="card" aria-label="ตั้งค่าเอนจิน">
      <div class="card-label">
        <span>Engine Control</span>
        <span id="activeEloTag"></span>
      </div>
      <div class="field-stack">
        <label for="engineSelect">เอนจินที่ใช้งาน</label>
        <select id="engineSelect"></select>
      </div>
      <div class="grid-3">
        <div class="field-stack">
          <label for="turnMode">ฝั่งที่เดิน</label>
          <select id="turnMode">
            <option value="auto">Auto</option>
            <option value="w">White</option>
            <option value="b">Black</option>
          </select>
        </div>
        <div class="field-stack">
          <label for="depthInput">Depth</label>
          <input type="number" id="depthInput" min="1" max="35" />
        </div>
        <div class="field-stack">
          <label for="multipvInput">Lines</label>
          <input type="number" id="multipvInput" min="1" max="3" />
        </div>
      </div>
    </section>

    <section class="card" id="slotsWrap" style="display:none;" aria-label="สล็อตคีย์ลัดสลับเอนจิน">
      <div class="card-label"><span>Quick Slots (Keybinds)</span></div>
      <div class="slots-grid" id="slotsGrid"></div>
    </section>

    <section class="card" aria-label="เลือกธีม">
      <div class="card-label"><span>Theme (ซิงก์กับโปรแกรมหลัก)</span></div>
      <div class="theme-grid" role="group" aria-label="Color themes">
        <button type="button" class="theme-btn" data-t="obsidian" aria-pressed="false">
          <span class="swatch swatch-obsidian" aria-hidden="true"></span>
          <span>Obsidian</span>
        </button>
        <button type="button" class="theme-btn" data-t="midnight" aria-pressed="false">
          <span class="swatch swatch-midnight" aria-hidden="true"></span>
          <span>Midnight</span>
        </button>
        <button type="button" class="theme-btn" data-t="lichess" aria-pressed="false">
          <span class="swatch swatch-lichess" aria-hidden="true"></span>
          <span>Walnut</span>
        </button>
        <button type="button" class="theme-btn" data-t="pearl" aria-pressed="false">
          <span class="swatch swatch-pearl" aria-hidden="true"></span>
          <span>Pearl</span>
        </button>
      </div>
    </section>

    <button type="button" class="primary full" id="analyzeBtn" style="margin-bottom:10px;">
      ⚡ วิเคราะห์กระดานตอนนี้
    </button>

    <section class="card" aria-label="การประเมินตำแหน่ง">
      <div class="card-label"><span>Live Evaluation</span><span id="evalMeta">-</span></div>
      <div class="eval-row">
        <div class="eval-score eq" id="evalScore">0.00</div>
        <div class="eval-move" id="evalMove">-</div>
      </div>
      <div class="eval-bar-wrap">
        <div class="eval-bar-top">
          <span class="eval-src" id="evalSourceBadge"><span class="eval-dot"></span><span id="evalSourceText">รอตำแหน่งกระดาน</span></span>
          <button type="button" class="eval-flip-btn" id="evalFlipBtn" title="สลับฝั่งมุมมองบาร์">W ⇄ B</button>
        </div>
        <div class="eval-bar" id="evalBar" role="progressbar" aria-label="Stockfish evaluation bar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50">
          <div class="eval-bar-white" id="evalBarWhite"></div>
          <div class="eval-bar-mid"></div>
          <div class="eval-bar-labels">
            <span class="eval-bar-lbl-w" id="evalLblLeft">W 50%</span>
            <span class="eval-bar-lbl-b" id="evalLblRight">50% B</span>
          </div>
        </div>
        <div class="eval-bar-caption">
          <span id="evalAdvText">เสมอ (0.00)</span>
          <span id="evalBestMove">SF best: -</span>
        </div>
      </div>
    </section>

    <section class="card" aria-label="ตาเดินแนะนำ">
      <div class="card-label"><span>Top Engine Lines</span></div>
      <div class="moves-box" id="movesBox">
        <div class="move-empty">กำลังตรวจสอบกระดาน...</div>
      </div>
    </section>

    <div class="hint">
      เพิ่มเอนจิน (.exe) และปรับ Personality ได้ที่โปรแกรม Chess Engine Studio
    </div>
  </div>

  <div id="toast"></div>

  <script>
    const params = new URLSearchParams(location.search);
    let token = params.get("token") || localStorage.getItem("ce_remote_token") || "";
    if (params.get("token")) localStorage.setItem("ce_remote_token", token);

    const $ = (id) => document.getElementById(id);
    const schedPresetButtons = Array.from(document.querySelectorAll("[data-rate-preset]"));
    let lastState = null;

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

    let evalBarFlipped = localStorage.getItem("ce_eval_flip") === "1";

    function scoreToWhitePct(entry) {
      if (!entry || typeof entry.score !== "number") return 50;
      if (entry.score_type === "mate") {
        if (entry.score > 0) return 97;
        if (entry.score < 0) return 3;
        return 50;
      }
      const cp = Math.max(-1000, Math.min(1000, entry.score));
      const winChance = 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
      return Math.max(4, Math.min(96, winChance));
    }

    function formatScore(entry) {
      if (!entry || typeof entry.score !== "number") return "0.00";
      if (entry.score_type === "mate") {
        if (entry.score === 0) return "M0";
        return entry.score > 0 ? `+M${entry.score}` : `-M${Math.abs(entry.score)}`;
      }
      return `${entry.score >= 0 ? "+" : ""}${(entry.score / 100).toFixed(2)}`;
    }

    function describeAdvantage(entry) {
      if (!entry || typeof entry.score !== "number") return "เสมอ (0.00)";
      if (entry.score_type === "mate") {
        if (entry.score === 0) return "รุกจน (M0)";
        return entry.score > 0 ? `ขาวชนะใน ${entry.score} ตา` : `ดำชนะใน ${Math.abs(entry.score)} ตา`;
      }
      const absCp = Math.abs(entry.score);
      const val = (absCp / 100).toFixed(2);
      if (absCp < 25) return `เสมอ (±${val})`;
      const side = entry.score > 0 ? "ขาว" : "ดำ";
      if (absCp < 100) return `${side}ได้เปรียบเล็กน้อย (+${val})`;
      if (absCp < 300) return `${side}ได้เปรียบชัดเจน (+${val})`;
      return `${side}ชนะขาด (+${val})`;
    }

    function renderEvalBarUI(snap, activeTop, activeName) {
      const hasSnap = snap && typeof snap.score === "number";
      const displayEntry = hasSnap ? snap : activeTop;
      const whitePct = scoreToWhitePct(displayEntry);

      const scoreEl = $("evalScore");
      scoreEl.textContent = formatScore(displayEntry);
      scoreEl.classList.remove("neg", "eq");
      if (!displayEntry || (displayEntry.score_type !== "mate" && Math.abs(displayEntry.score) < 25) || (displayEntry.score_type === "mate" && displayEntry.score === 0)) {
        scoreEl.classList.add("eq");
      } else if (displayEntry.score < 0) {
        scoreEl.classList.add("neg");
      }

      const barEl = $("evalBar");
      barEl.classList.toggle("flipped", evalBarFlipped);
      barEl.classList.toggle("is-stale", !!(snap && snap.status === "analyzing" && snap.is_stale));
      barEl.setAttribute("aria-valuenow", String(Math.round(whitePct)));
      $("evalBarWhite").style.width = `${whitePct.toFixed(1)}%`;

      const wRounded = Math.round(whitePct);
      const bRounded = 100 - wRounded;
      if (evalBarFlipped) {
        $("evalLblLeft").textContent = `B ${bRounded}%`;
        $("evalLblRight").textContent = `${wRounded}% W`;
      } else {
        $("evalLblLeft").textContent = `W ${wRounded}%`;
        $("evalLblRight").textContent = `${bRounded}% B`;
      }

      $("evalAdvText").textContent = describeAdvantage(displayEntry);
      $("evalBestMove").textContent = hasSnap && snap.best_move ? `SF best: ${snap.best_move}` : "SF best: -";

      const badge = $("evalSourceBadge");
      const badgeText = $("evalSourceText");
      badge.classList.remove("verified", "analyzing", "fallback");
      if (hasSnap) {
        const shortName = (snap.engine_name || "Stockfish").replace(/^Stockfish\s*/i, "SF ") || "SF";
        if (snap.status === "analyzing") {
          badge.classList.add("analyzing");
          badgeText.textContent = `${shortName} D${snap.depth || 0} · กำลังคำนวณ`;
        } else {
          badge.classList.add("verified");
          badgeText.textContent = `${shortName} D${snap.depth || 0} · แม่นยำ`;
        }
      } else if (snap && snap.status === "analyzing") {
        badge.classList.add("analyzing");
        badgeText.textContent = "SF กำลังคำนวณ...";
      } else if (snap && snap.status === "unavailable") {
        badge.classList.add("fallback");
        badgeText.textContent = "ไม่พบ Stockfish (อ้างอิงเอนจินหลัก)";
      } else if (activeTop) {
        badge.classList.add("fallback");
        badgeText.textContent = `อ้างอิง ${activeName || "เอนจินหลัก"}`;
      } else {
        badgeText.textContent = "รอตำแหน่งกระดาน";
      }

      const metaEl = $("evalMeta");
      const activeText = activeTop ? `${activeName || "-"} D${activeTop.depth || 0}` : `${activeName || "-"}`;
      metaEl.textContent = activeText;
      if (hasSnap && activeTop && snap.score_type === "cp" && activeTop.score_type === "cp") {
        const gap = Math.abs(snap.score - activeTop.score);
        if (gap >= 100) {
          const warn = document.createElement("span");
          warn.className = "eval-gap-warn";
          warn.textContent = ` (ต่าง SF ${(gap / 100).toFixed(1)})`;
          metaEl.appendChild(warn);
        }
      }
    }

    function renderLines(lines, boardStatus) {
      const movesBox = $("movesBox");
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

    function calcTargetsFromRate(total, rate) {
      const t = Math.max(1, Math.min(10000, parseInt(total, 10) || 100));
      const r = Math.max(0, Math.min(100, parseInt(rate, 10) || 0));
      const wins = Math.max(0, Math.min(t, Math.floor((t * r) / 100 + 0.5)));
      return { total: t, rate: r, wins, losses: t - wins };
    }

    function renderSchedulerPreview(upcoming) {
      const el = $("schedPreview");
      if (!el) return;
      el.textContent = "";
      const items = Array.isArray(upcoming) ? upcoming.slice(0, 12) : [];
      if (items.length === 0) {
        const empty = document.createElement("span");
        empty.style.fontSize = "10px";
        empty.style.color = "var(--text-muted)";
        empty.textContent = "ไม่มีคิวคงเหลือ";
        el.appendChild(empty);
        return;
      }
      items.forEach((item, idx) => {
        const chip = document.createElement("span");
        const isWin = item === "win";
        chip.className = `sched-chip ${isWin ? "is-w" : "is-l"}${idx === 0 ? " is-next" : ""}`;
        chip.textContent = isWin ? "W" : "L";
        chip.title = idx === 0 ? `ตาถัดไป: ${isWin ? "WIN" : "LOSS"}` : `คิว +${idx + 1}: ${isWin ? "WIN" : "LOSS"}`;
        el.appendChild(chip);
      });
    }

    function renderScheduler(sched, engines) {
      if (!sched) return;
      const enabled = !!sched.enabled;
      const total = sched.total_games ?? 100;
      const tw = sched.target_wins ?? 50;
      const tl = sched.target_losses ?? 50;
      const rate = typeof sched.win_rate === "number"
        ? sched.win_rate
        : total > 0 ? Math.floor((tw * 100) / total + 0.5) : 50;

      $("toggleScheduler").checked = enabled;
      $("schedOptionsBox").classList.toggle("is-disabled", !enabled);
      if (!isFocused($("schedTotal"))) $("schedTotal").value = total;
      if (!isFocused($("schedWinRate"))) $("schedWinRate").value = rate;
      schedPresetButtons.forEach((btn) => {
        btn.classList.toggle("active", parseInt(btn.getAttribute("data-rate-preset"), 10) === rate);
      });
      if (!isFocused($("schedTargetWins"))) $("schedTargetWins").value = tw;
      if (!isFocused($("schedTargetLosses"))) $("schedTargetLosses").value = tl;
      if (sched.pattern && !isFocused($("schedPattern"))) $("schedPattern").value = sched.pattern;
      if (!isFocused($("schedWinEngine"))) populateEngineOptions($("schedWinEngine"), engines, sched.win_engine_id || "", "-- เลือก --");
      if (!isFocused($("schedLoseEngine"))) populateEngineOptions($("schedLoseEngine"), engines, sched.lose_engine_id || "", "-- เลือก --");
      renderSchedulerPreview(sched.upcoming || []);

      const chip = $("schedStateChip");
      chip.className = "auto-state-chip";
      if (!enabled) {
        chip.textContent = "OFF";
      } else if (sched.complete) {
        chip.textContent = "DONE";
        chip.classList.add("is-on");
      } else {
        const tgt = String(sched.current_target || "win").toUpperCase();
        chip.textContent = `NEXT: ${tgt}`;
        chip.classList.add(tgt === "WIN" ? "is-on" : "is-warn");
      }
      $("schedProgressText").textContent = `${sched.played || 0}/${total} · W:${sched.wins || 0} L:${sched.losses || 0} D:${sched.draws || 0}`;
      $("schedTargetSummary").textContent = `${tw}W/${tl}L (${rate}%)`;
    }

    function sendSchedulerUpdate(patch = {}) {
      sendCmd({
        type: "update_session_scheduler",
        scheduler: {
          enabled: $("toggleScheduler").checked,
          pattern: $("schedPattern").value,
          win_engine_id: $("schedWinEngine").value,
          lose_engine_id: $("schedLoseEngine").value,
          ...patch
        }
      });
    }

    function syncAutoFieldVisibility() {
      const mode = $("autoMode").value || "blitz";
      $("customDelayRow").style.display = mode === "custom" ? "grid" : "none";
      $("autoCpLossWrap").style.display = mode === "fast" ? "none" : "flex";
      $("nextOptsRow").style.display = $("swNextGame").checked ? "block" : "none";
    }

    function render(st) {
      lastState = st;
      $("authBox").style.display = "none";
      $("app").style.display = "block";

      const theme = st.settings?.theme || st.ext?.prefs?.theme || "obsidian";
      document.documentElement.setAttribute("data-theme", theme);
      document.querySelectorAll(".theme-btn").forEach((b) => {
        const active = b.dataset.t === theme;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", String(active));
      });

      const extConn = !!st.ext_connected;
      $("connPill").className = extConn ? "status online" : "status offline";
      $("connText").textContent = extConn ? "Connected" : "No Tab";

      const ext = st.ext || {};
      const prefs = ext.prefs || {};
      $("boardStatus").textContent = ext.boardStatus || (extConn ? "เชื่อมต่อส่วนขยายแล้ว" : "เปิด Chess.com บน PC");

      const lines = (ext.lines && ext.lines.length > 0)
        ? ext.lines
        : (st.last_analysis ? [st.last_analysis] : []);
      const top = lines[0] || null;
      $("evalMove").textContent = top?.move || "-";
      renderEvalBarUI(st.eval_snapshot || null, top, st.active_engine_name || "-");
      renderLines(lines, ext.boardStatus);

      $("clockText").textContent = `Clock: ${fmtClock(ext.clockSec)}`;
      const lim = prefs.autoMaxGames || 0;
      $("gamesText").textContent = lim > 0 ? `Games: ${ext.gamesPlayedCount || 0}/${lim}` : `Games: ${ext.gamesPlayedCount || 0}`;

      const autoOn = !!prefs.autoPlay;
      $("swAutoPlay").checked = autoOn;
      $("autoOptionsBox").classList.toggle("is-disabled", !autoOn);
      const chip = $("autoStateChip");
      const label = ext.autoState || (autoOn ? "WAITING" : "OFF");
      let displayNote = ext.autoStatusNote || "";
      if (label === "NEXT_GAME_WAIT" && ext.nextGameInMs > 0) {
        displayNote = `${(ext.nextGameInMs / 1000).toFixed(1)}s`;
      }
      chip.textContent = displayNote && autoOn ? `${label} · ${displayNote}` : label;
      chip.className = "auto-state-chip";
      if (autoOn) chip.classList.add("is-on");
      else if (label === "STOPPED") chip.classList.add("is-warn");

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
      syncAutoFieldVisibility();

      if (!isFocused($("turnMode"))) $("turnMode").value = prefs.turnMode || "auto";
      if (!isFocused($("depthInput")) && st.settings?.depth) $("depthInput").value = st.settings.depth;
      if (!isFocused($("multipvInput")) && st.settings?.multipv) $("multipvInput").value = st.settings.multipv;

      const engines = st.engines || [];
      let activeEngine = null;
      const engSel = $("engineSelect");
      if (!isFocused(engSel)) {
        engSel.textContent = "";
        if (engines.length === 0) {
          const opt = document.createElement("option");
          opt.value = "";
          opt.textContent = "-- เพิ่มเอนจินใน Studio --";
          engSel.appendChild(opt);
        } else {
          engines.forEach((e) => {
            const o = document.createElement("option");
            o.value = e.id;
            o.textContent = e.name;
            if (e.id === st.active_engine_id) {
              o.selected = true;
              activeEngine = e;
            }
            engSel.appendChild(o);
          });
        }
      } else {
        activeEngine = engines.find((e) => e.id === st.active_engine_id) || null;
      }
      $("activeEloTag").textContent = activeEngine?.elo ? `ELO ${activeEngine.elo}` : "";

      const assigned = (st.keybinds || []).filter((k) => k.engine_id && engines.some((e) => e.id === k.engine_id));
      const sw = $("slotsWrap");
      const sg = $("slotsGrid");
      if (assigned.length === 0) {
        sw.style.display = "none";
      } else {
        sw.style.display = "block";
        sg.textContent = "";
        assigned.forEach((k) => {
          const eng = engines.find((e) => e.id === k.engine_id);
          if (!eng) return;
          const b = document.createElement("button");
          b.type = "button";
          b.className = "slot-btn" + (eng.id === st.active_engine_id ? " active" : "");

          const nameEl = document.createElement("span");
          nameEl.className = "slot-name";
          nameEl.textContent = eng.name;
          b.appendChild(nameEl);

          if (k.key) {
            const keyEl = document.createElement("span");
            keyEl.className = "slot-key";
            keyEl.textContent = k.key;
            b.appendChild(keyEl);
          }

          b.onclick = () => sendCmd({ type: "select_engine", engine_id: eng.id, slot: k.slot, key: k.key || "" });
          sg.appendChild(b);
        });
      }

      renderScheduler(st.session_scheduler || {}, engines);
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
          autoMaxGames: Math.max(0, Math.min(10000, parseInt($("autoMaxGames").value, 10) || 0)),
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
    $("swAutoPlay").addEventListener("change", () => {
      sendCmd({ type: "set_auto_play", enabled: $("swAutoPlay").checked });
    });
    $("autoToggleBtn").onclick = () => {
      const cur = !!lastState?.ext?.prefs?.autoPlay;
      sendCmd({ type: "set_auto_play", enabled: !cur });
    };
    $("panicStopBtn").onclick = () => sendCmd({ type: "stop_auto_play" });
    $("analyzeBtn").onclick = () => sendCmd({ type: "force_analyze" });
    $("evalFlipBtn").onclick = () => {
      evalBarFlipped = !evalBarFlipped;
      localStorage.setItem("ce_eval_flip", evalBarFlipped ? "1" : "0");
      if (lastState) {
        const ext = lastState.ext || {};
        const top = (ext.lines || [])[0] || (lastState.last_analysis || null);
        renderEvalBarUI(lastState.eval_snapshot || null, top, lastState.active_engine_name || "-");
      }
    };
    ["swEnabled","swEvalBar","swBadge","swQuickMove","swPersistent","swNextGame","autoMode","autoMinDepth","autoMinDelay","autoMaxDelay","autoMaxCpLoss","autoNextType","autoNextDelay","turnMode"].forEach((id) => {
      $(id).addEventListener("change", () => {
        syncAutoFieldVisibility();
        sendPrefs();
      });
    });
    $("autoMaxGames").addEventListener("change", () => {
      const val = Math.max(0, Math.min(10000, parseInt($("autoMaxGames").value, 10) || 0));
      $("autoMaxGames").value = val;
      if (val > 0) {
        const calc = calcTargetsFromRate(val, $("schedWinRate").value);
        $("schedTotal").value = calc.total;
        $("schedTargetWins").value = calc.wins;
        $("schedTargetLosses").value = calc.losses;
      }
      sendPrefs({ autoMaxGames: val });
    });

    // Scheduler events
    $("toggleScheduler").addEventListener("change", () => sendSchedulerUpdate());
    $("schedTotal").addEventListener("change", () => {
      const calc = calcTargetsFromRate($("schedTotal").value, $("schedWinRate").value);
      $("schedTotal").value = calc.total;
      $("autoMaxGames").value = calc.total;
      $("schedTargetWins").value = calc.wins;
      $("schedTargetLosses").value = calc.losses;
      sendSchedulerUpdate({ total_games: calc.total, win_rate: calc.rate });
    });
    $("schedWinRate").addEventListener("change", () => {
      const calc = calcTargetsFromRate($("schedTotal").value, $("schedWinRate").value);
      $("schedWinRate").value = calc.rate;
      $("schedTargetWins").value = calc.wins;
      $("schedTargetLosses").value = calc.losses;
      sendSchedulerUpdate({ total_games: calc.total, win_rate: calc.rate });
    });
    schedPresetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const preset = parseInt(btn.getAttribute("data-rate-preset"), 10);
        const calc = calcTargetsFromRate($("schedTotal").value, preset);
        $("schedWinRate").value = calc.rate;
        $("schedTargetWins").value = calc.wins;
        $("schedTargetLosses").value = calc.losses;
        sendSchedulerUpdate({ total_games: calc.total, win_rate: calc.rate });
      });
    });
    $("schedTargetWins").addEventListener("change", () => {
      const total = Math.max(1, parseInt($("schedTotal").value, 10) || 100);
      const wins = Math.max(0, Math.min(total, parseInt($("schedTargetWins").value, 10) || 0));
      const losses = total - wins;
      const rate = Math.floor((wins * 100) / total + 0.5);
      $("schedTargetWins").value = wins;
      $("schedTargetLosses").value = losses;
      $("schedWinRate").value = rate;
      sendSchedulerUpdate({ target_wins: wins });
    });
    $("schedTargetLosses").addEventListener("change", () => {
      const total = Math.max(1, parseInt($("schedTotal").value, 10) || 100);
      const losses = Math.max(0, Math.min(total, parseInt($("schedTargetLosses").value, 10) || 0));
      const wins = total - losses;
      const rate = Math.floor((wins * 100) / total + 0.5);
      $("schedTargetLosses").value = losses;
      $("schedTargetWins").value = wins;
      $("schedWinRate").value = rate;
      sendSchedulerUpdate({ target_losses: losses });
    });
    $("schedPattern").addEventListener("change", () => {
      sendSchedulerUpdate({ pattern: $("schedPattern").value, shuffle: true });
    });
    $("schedWinEngine").addEventListener("change", () => sendSchedulerUpdate());
    $("schedLoseEngine").addEventListener("change", () => sendSchedulerUpdate());
    $("schedAddWinBtn").addEventListener("click", () => sendCmd({ type: "session_record_result", result: "win" }));
    $("schedAddLossBtn").addEventListener("click", () => sendCmd({ type: "session_record_result", result: "loss" }));
    $("schedAddDrawBtn").addEventListener("click", () => sendCmd({ type: "session_record_result", result: "draw" }));
    $("schedShuffleBtn").addEventListener("click", () => sendCmd({ type: "session_shuffle" }));
    $("schedResetBtn").addEventListener("click", () => sendCmd({ type: "session_reset" }));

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
    setInterval(() => { if (!document.hidden && token) poll(); }, 1200);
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
