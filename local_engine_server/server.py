import asyncio
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional, Set, Tuple

import websockets

from engine_manager import (
    ConfigStore,
    StockfishEvalSnapshot,
    UCIEngineManager,
    prettify_engine_name,
    probe_uci_engine_sync,
)
from hotkey_manager import GlobalHotkeyManager, parse_hotkey_combo
from mobile_remote import MobileRemoteServer, generate_pin


# ---------------------------------------------------------
# Curated Theme Palettes (Synced with Browser Extension)
# ---------------------------------------------------------
THEME_LABELS = {
    "obsidian": "Obsidian Emerald",
    "midnight": "Midnight Sapphire",
    "lichess": "Classic Walnut",
    "pearl": "Pearl Light",
}

THEMES: Dict[str, Dict[str, str]] = {
    "obsidian": {
        "bg_app": "#0d0f14",
        "bg_panel": "#14171f",
        "bg_card": "#1b1f29",
        "bg_card_hover": "#232836",
        "bg_input": "#10131a",
        "bg_log": "#090b0f",
        "border_subtle": "#262c3b",
        "border_strong": "#363f54",
        "accent": "#10b981",
        "accent_hover": "#059669",
        "accent_fg": "#041a12",
        "accent_soft": "#102a22",
        "accent_soft_fg": "#34d399",
        "accent_secondary": "#22d3ee",
        "text_main": "#f1f5f9",
        "text_sub": "#94a3b8",
        "text_muted": "#728098",
        "danger": "#f43f5e",
        "danger_soft": "#2c141d",
        "scroll_trough": "#14171f",
        "scroll_thumb": "#333c4f",
        "scroll_thumb_active": "#475569",
        "check_bg": "#1b1f29",
        "check_select": "#10b981",
        "menu_bg": "#1b1f29",
        "menu_fg": "#f1f5f9",
        "menu_active_bg": "#10b981",
        "menu_active_fg": "#041a12",
    },
    "midnight": {
        "bg_app": "#090d16",
        "bg_panel": "#0f1624",
        "bg_card": "#162033",
        "bg_card_hover": "#1e2c45",
        "bg_input": "#0b111d",
        "bg_log": "#060911",
        "border_subtle": "#22304a",
        "border_strong": "#33486e",
        "accent": "#38bdf8",
        "accent_hover": "#0ea5e9",
        "accent_fg": "#041522",
        "accent_soft": "#10253a",
        "accent_soft_fg": "#7dd3fc",
        "accent_secondary": "#818cf8",
        "text_main": "#f8fafc",
        "text_sub": "#94a3b8",
        "text_muted": "#7084a1",
        "danger": "#fb7185",
        "danger_soft": "#2e1420",
        "scroll_trough": "#0f1624",
        "scroll_thumb": "#2c3d5c",
        "scroll_thumb_active": "#435c85",
        "check_bg": "#162033",
        "check_select": "#38bdf8",
        "menu_bg": "#162033",
        "menu_fg": "#f8fafc",
        "menu_active_bg": "#38bdf8",
        "menu_active_fg": "#041522",
    },
    "lichess": {
        "bg_app": "#161512",
        "bg_panel": "#1f1d19",
        "bg_card": "#26241f",
        "bg_card_hover": "#312e28",
        "bg_input": "#141310",
        "bg_log": "#100f0c",
        "border_subtle": "#36332c",
        "border_strong": "#4d473d",
        "accent": "#d97706",
        "accent_hover": "#b45309",
        "accent_fg": "#1c0e02",
        "accent_soft": "#302212",
        "accent_soft_fg": "#fbbf24",
        "accent_secondary": "#84cc16",
        "text_main": "#f5f0e6",
        "text_sub": "#b3aa9c",
        "text_muted": "#8a8072",
        "danger": "#ef4444",
        "danger_soft": "#321818",
        "scroll_trough": "#1f1d19",
        "scroll_thumb": "#454036",
        "scroll_thumb_active": "#5c5548",
        "check_bg": "#26241f",
        "check_select": "#d97706",
        "menu_bg": "#26241f",
        "menu_fg": "#f5f0e6",
        "menu_active_bg": "#d97706",
        "menu_active_fg": "#1c0e02",
    },
    "pearl": {
        "bg_app": "#f1f5f9",
        "bg_panel": "#ffffff",
        "bg_card": "#f8fafc",
        "bg_card_hover": "#eef2f6",
        "bg_input": "#f8fafc",
        "bg_log": "#0f172a",
        "border_subtle": "#cbd5e1",
        "border_strong": "#94a3b8",
        "accent": "#059669",
        "accent_hover": "#047857",
        "accent_fg": "#ffffff",
        "accent_soft": "#dcfce7",
        "accent_soft_fg": "#047857",
        "accent_secondary": "#0284c7",
        "text_main": "#0f172a",
        "text_sub": "#475569",
        "text_muted": "#64748b",
        "danger": "#e11d48",
        "danger_soft": "#ffe4e6",
        "scroll_trough": "#f1f5f9",
        "scroll_thumb": "#cbd5e1",
        "scroll_thumb_active": "#94a3b8",
        "check_bg": "#ffffff",
        "check_select": "#059669",
        "menu_bg": "#ffffff",
        "menu_fg": "#0f172a",
        "menu_active_bg": "#059669",
        "menu_active_fg": "#ffffff",
    },
}


def get_engine_badge_style(name: str, is_light: bool = False) -> Tuple[str, str, str]:
    low = name.lower()
    if "maia" in low:
        return ("M", "#db2777" if is_light else "#f472b6", "#fce7f3" if is_light else "#2d1624")
    if "lc0" in low or "leela" in low:
        return ("λ", "#7c3aed" if is_light else "#a78bfa", "#ede9fe" if is_light else "#221a36")
    if "fairy" in low:
        return ("♛", "#d97706" if is_light else "#fbbf24", "#fef3c7" if is_light else "#2d2210")
    if "stockfish" in low:
        return ("♞", "#059669" if is_light else "#34d399", "#d1fae5" if is_light else "#122b21")
    if "rubi" in low:
        return ("♟", "#e11d48" if is_light else "#fb7185", "#ffe4e6" if is_light else "#2f161e")
    if "rodent" in low:
        return ("⚙", "#0284c7" if is_light else "#38bdf8", "#e0f2fe" if is_light else "#122638")
    if "komodo" in low or "dragon" in low:
        return ("🐉", "#b45309" if is_light else "#f59e0b", "#fef3c7" if is_light else "#2b2110")
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "AI"
    return (initials[:2], "#0284c7" if is_light else "#38bdf8", "#e0f2fe" if is_light else "#132533")


def format_search_summary(eng: Dict[str, Any]) -> str:
    mode = eng.get("search_mode", "Depth")
    val = eng.get("search_value", 16)
    if mode == "Nodes":
        return f"{val:,} nodes" if isinstance(val, int) else f"{val} nodes"
    if mode == "Time":
        return f"{val}s / move"
    return f"Depth {val}"


class EngineStudioApp:
    def __init__(self):
        self.config = ConfigStore()
        self.clients: Set[websockets.WebSocketServerProtocol] = set()
        self.loop = asyncio.new_event_loop()
        self.engine_mgr = UCIEngineManager(self.config, on_log=self.log)
        self.engine_mgr.on_analysis_callback = self.broadcast_analysis
        self.eval_snapshot = StockfishEvalSnapshot(self.config, on_log=self.log)
        self.server = None
        self.log_visible = False
        self.log_buffer: List[str] = []
        self.last_analysis_info: Optional[Tuple[str, str, int]] = None
        self.search_query: str = ""

        # Resolve initial theme safely
        saved_theme = str(self.config.data.get("settings", {}).get("theme", "obsidian"))
        self.theme_key = saved_theme if saved_theme in THEMES else "obsidian"
        self.t = THEMES[self.theme_key]

        self.selected_engine_id: Optional[str] = self.config.data.get("active_engine_id")
        if not self.selected_engine_id and self.config.data["engines"]:
            self.selected_engine_id = self.config.data["engines"][0]["id"]

        # Inspector form variable references
        self.inspector_vars: Dict[str, Any] = {}
        self.option_widget_vars: Dict[str, Any] = {}
        self._save_flash_job: Optional[str] = None
        self._toast_hide_job: Optional[str] = None
        self._toast_frame: Optional[tk.Frame] = None
        self._keybind_recording = False
        self.ext_state: Dict[str, Any] = {}
        self.last_analysis_line: Optional[Dict[str, Any]] = None

        # Global OS-level hotkey listener (Windows RegisterHotKey)
        self.hotkey_mgr = GlobalHotkeyManager(
            on_trigger=self._on_global_hotkey,
            on_log=self.log,
        )

        # LAN Mobile Remote HTTP server (started on demand from UI)
        settings = self.config.data.setdefault("settings", {})
        remote_port = int(settings.get("remote_port", 8766))
        remote_pin = str(settings.get("remote_pin", "")).strip() or generate_pin()
        settings["remote_port"] = remote_port
        settings["remote_pin"] = remote_pin
        self.mobile_remote = MobileRemoteServer(
            port=remote_port,
            pin=remote_pin,
            get_state=self._build_mobile_state,
            on_command=self._handle_mobile_command,
            on_log=self.log,
        )

        self.async_thread = threading.Thread(target=self._run_async_loop, daemon=True)
        self.async_thread.start()

        self._build_gui()
        self._sync_hotkeys()

    def _run_async_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._start_server())
        self.loop.run_forever()

    async def _start_server(self):
        port = int(self.config.data["settings"].get("port", 8765))
        self.server = await websockets.serve(self._ws_handler, "127.0.0.1", port)
        self.log(f"WebSocket server active on ws://127.0.0.1:{port}")
        if self.config.get_active_engine():
            await self.engine_mgr.start_active_engine()

    async def _ws_handler(self, websocket):
        self.clients.add(websocket)
        self._update_client_count()
        self.log("Browser extension connected.")
        try:
            await websocket.send(json.dumps(self._build_state_payload()))
            async for message in websocket:
                try:
                    await self._handle_message(websocket, message)
                except Exception as e:
                    self.log(f"[ws] message handler error: {e}")
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            self._update_client_count()
            self.log("Browser extension disconnected.")

    async def _handle_message(self, websocket, raw_msg: str):
        try:
            data = json.loads(raw_msg)
        except json.JSONDecodeError:
            return

        msg_type = data.get("type")

        if msg_type == "get_state":
            await websocket.send(json.dumps(self._build_state_payload()))

        elif msg_type == "analyze":
            fen = data.get("fen")
            depth = data.get("depth")
            multipv = data.get("multipv")
            request_id = data.get("request_id")
            if fen:
                if self.mobile_remote.running and not self._is_active_engine_full_stockfish():
                    self.eval_snapshot.schedule(fen)
                await self.engine_mgr.analyze_fen(
                    fen,
                    depth=depth,
                    multipv=multipv,
                    request_id=request_id,
                )

        elif msg_type == "ext_state":
            payload = data.get("state")
            if isinstance(payload, dict):
                self.ext_state = payload
                ext_fen = payload.get("fen")
                if ext_fen and self.mobile_remote.running and not self._is_active_engine_full_stockfish():
                    self.eval_snapshot.schedule(str(ext_fen))

        elif msg_type == "stop":
            await self.engine_mgr.stop_search()

        elif msg_type == "select_engine":
            engine_id = data.get("engine_id")
            if engine_id and self.config.get_engine(engine_id):
                await self._switch_engine_with_notify(
                    engine_id=engine_id,
                    slot=data.get("slot"),
                    key=data.get("key", ""),
                    source=data.get("source", "ui"),
                )

        elif msg_type == "update_keybinds":
            kbs = data.get("keybinds")
            if isinstance(kbs, list):
                self.config.set_keybinds(kbs)
                if "global_hotkeys" in data:
                    self.config.data["settings"]["global_hotkeys"] = bool(data["global_hotkeys"])
                    self.config.save()
                self._sync_hotkeys()
                self._refresh_all_safe()
                await self._broadcast(self._build_state_payload())

        elif msg_type == "update_session_scheduler":
            updates = data.get("scheduler")
            if isinstance(updates, dict):
                status = self.config.update_session_scheduler(updates)
                self.log(
                    f"[scheduler] updated: enabled={status['enabled']} "
                    f"pattern={status['pattern']} rate={status['win_rate']}% "
                    f"target={status['target_wins']}W/{status['target_losses']}L "
                    f"{status['played']}/{status['total_games']} "
                    f"(W:{status['wins']} L:{status['losses']} D:{status['draws']}) "
                    f"next={status['current_target'].upper()}"
                )
                await self._apply_scheduler_engine(source="scheduler")
                await self._broadcast(self._build_state_payload())

        elif msg_type == "session_shuffle":
            status = self.config.shuffle_session_scheduler()
            self.log(
                f"[scheduler] shuffled ({status['pattern']}): "
                f"next={status['current_target'].upper()}"
            )
            await self._apply_scheduler_engine(source="scheduler")
            await self._broadcast(self._build_state_payload())

        elif msg_type == "session_record_result":
            result = str(data.get("result") or "").strip().lower()
            ok, rec_status = self.config.record_session_game_result(result, game_id="")
            status = self.config.get_session_scheduler_status()
            if ok:
                msg_txt = (
                    f"บันทึกผล {status['played']}/{status['total_games']} ({result.upper()}) · "
                    f"W:{status['wins']} L:{status['losses']} D:{status['draws']}"
                )
                if rec_status == "completed":
                    msg_txt = f"ครบโควตา! {msg_txt}"
                else:
                    msg_txt = f"{msg_txt} → ตาต่อไป: {status['current_target'].upper()}"
                self.log(f"[scheduler] manual {msg_txt}")
                self._show_toast_safe(msg_txt)
                if rec_status != "completed":
                    await self._apply_scheduler_engine(source="scheduler")
                await self._broadcast(self._build_state_payload())

        elif msg_type == "session_reset":
            status = self.config.reset_session_scheduler()
            self.log(
                f"[scheduler] reset: 0/{status['total_games']} next={status['current_target'].upper()}"
            )
            self._show_toast_safe(
                f"รีเซ็ตคิวแพ้-ชนะแล้ว · ตาต่อไป: {status['current_target'].upper()}"
            )
            await self._apply_scheduler_engine(source="scheduler")
            await self._broadcast(self._build_state_payload())

        elif msg_type == "session_game_start":
            sched = self.config.get_session_scheduler()
            if sched.get("enabled"):
                game_id = str(data.get("game_id") or "")
                target = self.config.start_session_game(game_id=game_id)
                status = self.config.get_session_scheduler_status()
                self.log(
                    f"[scheduler] game_start {game_id or '-'}: "
                    f"G{status['played'] + 1}/{status['total_games']} target={target.upper()}"
                )
                await self._apply_scheduler_engine(source="scheduler")
                await self._broadcast(self._build_state_payload())

        elif msg_type == "session_game_end":
            sched = self.config.get_session_scheduler()
            if sched.get("enabled"):
                result = str(data.get("result") or "").strip().lower()
                game_id = str(data.get("game_id") or "")
                ok, rec_status = self.config.record_session_game_result(result, game_id=game_id)
                status = self.config.get_session_scheduler_status()
                if ok:
                    msg_txt = (
                        f"จบตา {status['played']}/{status['total_games']} ({result.upper()}) · "
                        f"W:{status['wins']} L:{status['losses']} D:{status['draws']}"
                    )
                    if rec_status == "completed":
                        msg_txt = f"ครบโควตา! {msg_txt}"
                    else:
                        msg_txt = f"{msg_txt} → ตาต่อไป: {status['current_target'].upper()}"
                    self.log(f"[scheduler] {msg_txt}")
                    self._show_toast_safe(msg_txt)
                    if rec_status != "completed":
                        await self._apply_scheduler_engine(source="scheduler")
                    await self._broadcast(self._build_state_payload())
                else:
                    self.log(f"[scheduler] game_end ignored ({rec_status}): result={result} id={game_id}")

        elif msg_type == "update_settings":
            updates: Dict[str, Any] = {}
            for key in ("depth", "movetime", "multipv", "threads", "hash"):
                if key in data:
                    try:
                        updates[key] = int(data[key])
                    except (TypeError, ValueError):
                        pass
            if "theme" in data and str(data["theme"]) in THEMES:
                updates["theme"] = str(data["theme"])
            if "global_hotkeys" in data:
                updates["global_hotkeys"] = bool(data["global_hotkeys"])
            if updates:
                self.config.update_settings(**updates)
                if "theme" in updates and updates["theme"] != self.theme_key:
                    self._apply_theme_safe(updates["theme"], broadcast=False)
                if "global_hotkeys" in updates:
                    self._sync_hotkeys()
                await self.engine_mgr.apply_options()
                self._refresh_inspector_safe()
                await self._broadcast(self._build_state_payload())
                await self.engine_mgr.reanalyze_last()

    async def _apply_scheduler_engine(self, source: str = "scheduler"):
        sched = self.config.get_session_scheduler()
        if not sched.get("enabled"):
            return
        eng_id = self.config.get_scheduled_engine_id()
        if not eng_id:
            target = str(sched.get("current_target", "win")).upper()
            self.log(f"[scheduler] no engine assigned for {target} round")
            return
        if eng_id == self.config.data.get("active_engine_id"):
            return
        await self._switch_engine_with_notify(
            engine_id=eng_id,
            source=source,
        )

    def _build_state_payload(self):
        return {
            "type": "state",
            "engines": self.config.data["engines"],
            "active_engine_id": self.config.data["active_engine_id"],
            "settings": {
                **self.config.data["settings"],
                "theme": self.theme_key,
            },
            "keybinds": self.config.get_keybinds(),
            "session_scheduler": self.config.get_session_scheduler_status(),
        }

    # ---------------------------------------------------------
    # Keybind Slots, Global Hotkeys & Notifications
    # ---------------------------------------------------------
    def _sync_hotkeys(self):
        enabled = bool(self.config.data.get("settings", {}).get("global_hotkeys", True))
        self.hotkey_mgr.register_slots(self.config.get_keybinds(), enabled=enabled)

    def _get_engine_slot_badges(self, engine_id: str) -> List[str]:
        badges: List[str] = []
        for kb in self.config.get_keybinds():
            if kb.get("engine_id") == engine_id and kb.get("key"):
                badges.append(str(kb["key"]))
        return badges

    def _on_global_hotkey(self, slot_num: int):
        if hasattr(self, "root"):
            self.root.after(0, lambda s=slot_num: self._trigger_slot_switch(s, source="hotkey"))

    def _trigger_slot_switch(self, slot_num: int, source: str = "hotkey"):
        target = next((kb for kb in self.config.get_keybinds() if int(kb.get("slot", 0)) == slot_num), None)
        if not target:
            return
        eng_id = target.get("engine_id", "")
        key_label = target.get("key", "")
        if not eng_id:
            self._show_toast(f"Slot {slot_num} ({key_label}) ยังไม่ได้ตั้งค่าเอนจิน", is_warning=True)
            return
        eng = self.config.get_engine(eng_id)
        if not eng:
            self._show_toast(f"ไม่พบเอนจินใน Slot {slot_num}", is_warning=True)
            return
        self.selected_engine_id = eng_id
        asyncio.run_coroutine_threadsafe(
            self._switch_engine_with_notify(eng_id, slot=slot_num, key=key_label, source=source),
            self.loop,
        )

    async def _switch_engine_with_notify(
        self,
        engine_id: str,
        slot: Optional[int] = None,
        key: str = "",
        source: str = "ui",
    ):
        eng = self.config.get_engine(engine_id)
        if not eng:
            return
        prev_id = self.config.data.get("active_engine_id")
        changed = prev_id != engine_id
        self.selected_engine_id = engine_id
        if changed:
            self.config.set_active_engine(engine_id)
            try:
                await self.engine_mgr.start_active_engine()
                await self.engine_mgr.reanalyze_last()
            except Exception as e:
                self.log(f"[engine] switch failed for {eng.get('name', engine_id)}: {e}")
                self._show_toast_safe(f"สลับเอนจินไม่สำเร็จ: {eng.get('name', engine_id)}", is_warning=True)
        self._refresh_all_safe()
        await self._broadcast(self._build_state_payload())

        slot_txt = f"Slot {slot}" if slot else ""
        if key:
            slot_txt = f"{slot_txt} · {key}".strip(" ·")
        title = f"สลับเอนจิน → {eng['name']}" if changed else f"ใช้งานอยู่: {eng['name']}"
        if slot_txt:
            title = f"{title} ({slot_txt})"
        self._show_toast_safe(title)
        self.log(f"[{source}] {title}")

        await self._broadcast({
            "type": "engine_switched",
            "engine": eng,
            "slot": slot,
            "key": key,
            "changed": changed,
            "source": source,
        })

    def _show_toast_safe(self, message: str, is_warning: bool = False):
        if hasattr(self, "root"):
            self.root.after(0, lambda: self._show_toast(message, is_warning=is_warning))

    def _show_toast(self, message: str, is_warning: bool = False):
        if not hasattr(self, "root") or not self.root.winfo_exists():
            return
        t = self.t
        if self._toast_hide_job:
            try:
                self.root.after_cancel(self._toast_hide_job)
            except Exception:
                pass
            self._toast_hide_job = None
        if self._toast_frame and self._toast_frame.winfo_exists():
            self._toast_frame.destroy()

        border_col = t["danger"] if is_warning else t["accent"]
        bg_col = t["danger_soft"] if is_warning else t["accent_soft"]
        fg_col = t["danger"] if is_warning else t["accent_soft_fg"]
        icon_txt = "⚠" if is_warning else "⚡"

        frame = tk.Frame(
            self.root,
            bg=bg_col,
            highlightbackground=border_col,
            highlightthickness=2,
            padx=14,
            pady=8,
        )
        tk.Label(
            frame,
            text=f"{icon_txt}  {message}",
            bg=bg_col,
            fg=fg_col,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        frame.place(relx=0.5, rely=1.0, y=-46, anchor="s")
        frame.lift()
        self._toast_frame = frame
        self._toast_hide_job = self.root.after(2600, self._hide_toast)

    def _hide_toast(self):
        self._toast_hide_job = None
        if self._toast_frame and self._toast_frame.winfo_exists():
            self._toast_frame.destroy()
        self._toast_frame = None

    def _on_window_keypress(self, event):
        if self._keybind_recording:
            return
        widget = event.widget
        if isinstance(widget, (tk.Entry, tk.Text, tk.Spinbox, ttk.Combobox)):
            return
        combo = self._format_tk_key_event(event)
        if not combo:
            return
        norm = combo.lower()
        for kb in self.config.get_keybinds():
            if kb.get("engine_id") and str(kb.get("key", "")).strip().lower() == norm:
                self._trigger_slot_switch(int(kb["slot"]), source="window")
                return

    @staticmethod
    def _format_tk_key_event(event) -> Optional[str]:
        keysym = event.keysym or ""
        if keysym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L", "Super_R", "Meta_L", "Meta_R"):
            return None
        state = int(getattr(event, "state", 0))
        parts: List[str] = []
        if state & 0x0004:
            parts.append("Ctrl")
        if state & 0x0008 or state & 0x20000:
            parts.append("Alt")
        if state & 0x0001:
            parts.append("Shift")

        key_map = {
            "minus": "-", "equal": "=", "bracketleft": "[", "bracketright": "]",
            "semicolon": ";", "apostrophe": "'", "comma": ",", "period": ".",
            "slash": "/", "grave": "`", "space": "Space", "return": "Enter",
        }
        low = keysym.lower()
        if low in key_map:
            key_name = key_map[low]
        elif len(keysym) == 1:
            key_name = keysym.upper()
        elif low.startswith("f") and low[1:].isdigit():
            key_name = keysym.upper()
        else:
            key_name = keysym.capitalize()
        parts.append(key_name)
        return "+".join(parts)

    def _open_keybinds_dialog(self):
        t = self.t
        dlg = tk.Toplevel(self.root)
        dlg.title("ตั้งค่า Keybinds สลับเอนจิน (Engine Slots)")
        dlg.geometry("640x560")
        dlg.minsize(580, 520)
        dlg.configure(bg=t["bg_app"])
        dlg.transient(self.root)
        dlg.grab_set()

        # Header
        head = tk.Frame(dlg, bg=t["bg_panel"], padx=18, pady=12)
        head.pack(fill="x")
        tk.Frame(dlg, bg=t["border_subtle"], height=1).pack(fill="x")
        tk.Label(
            head,
            text="⌨  Engine Slot Keybinds",
            bg=t["bg_panel"],
            fg=t["text_main"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            head,
            text="เลือกเอนจินใส่สล็อตแล้วตั้งปุ่มลัด เช่น Alt+1, Ctrl+Shift+Q หรือ F6 เพื่อสลับเอนจินได้ทันที",
            bg=t["bg_panel"],
            fg=t["text_sub"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(dlg, bg=t["bg_app"], padx=18, pady=12)

        def _on_close_dlg():
            _stop_recording()
            dlg.destroy()

        foot = tk.Frame(dlg, bg=t["bg_panel"], padx=18, pady=10)
        foot.pack(side="bottom", fill="x")
        tk.Frame(dlg, bg=t["border_subtle"], height=1).pack(side="bottom", fill="x")

        body.pack(fill="both", expand=True)

        engines = self.config.data["engines"]
        eng_labels = ["— ว่าง (ไม่กำหนด) —"] + [f"{e['name']}  ({e['id']})" for e in engines]
        id_to_label = {e["id"]: f"{e['name']}  ({e['id']})" for e in engines}
        label_to_id = {f"{e['name']}  ({e['id']})": e["id"] for e in engines}

        slot_rows_state: List[Dict[str, Any]] = []
        recording_state: Dict[str, Any] = {"active_idx": None, "btn": None}

        conflict_lbl = tk.Label(
            body,
            text="",
            bg=t["bg_app"],
            fg=t["danger"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        )

        def _update_conflicts():
            seen: Dict[str, int] = {}
            dups: List[str] = []
            for row in slot_rows_state:
                k = row["key_var"].get().strip()
                if not k:
                    continue
                low = k.lower()
                if low in seen:
                    dups.append(k)
                seen[low] = row["slot"]
            if dups:
                conflict_lbl.config(text=f"⚠ พบปุ่มลัดซ้ำกัน: {', '.join(sorted(set(dups)))}")
            else:
                conflict_lbl.config(text="")

        def _stop_recording():
            if recording_state["btn"] and recording_state["btn"].winfo_exists():
                recording_state["btn"].config(
                    text="กดปุ่ม...",
                    bg=t["bg_card_hover"],
                    fg=t["text_main"],
                )
            recording_state["active_idx"] = None
            recording_state["btn"] = None
            self._keybind_recording = False

        def _start_recording(idx: int, btn: tk.Button):
            if recording_state["active_idx"] == idx:
                _stop_recording()
                return
            _stop_recording()
            recording_state["active_idx"] = idx
            recording_state["btn"] = btn
            self._keybind_recording = True
            btn.config(text="กำลังรอปุ่ม...", bg=t["accent"], fg=t["accent_fg"])
            dlg.focus_set()

        def _on_dlg_key(event):
            idx = recording_state["active_idx"]
            if idx is None:
                return
            if event.keysym == "Escape":
                _stop_recording()
                return "break"
            combo = self._format_tk_key_event(event)
            if not combo:
                return "break"
            slot_rows_state[idx]["key_var"].set(combo)
            _stop_recording()
            _update_conflicts()
            return "break"

        dlg.bind("<KeyPress>", _on_dlg_key)

        for idx, kb in enumerate(self.config.get_keybinds()):
            card = tk.Frame(
                body,
                bg=t["bg_panel"],
                highlightbackground=t["border_subtle"],
                highlightthickness=1,
                padx=12,
                pady=8,
            )
            card.pack(fill="x", pady=4)

            tk.Label(
                card,
                text=f"Slot {kb['slot']}",
                bg=t["accent_soft"],
                fg=t["accent_soft_fg"],
                font=("Segoe UI", 8, "bold"),
                width=7,
                pady=3,
            ).pack(side="left", padx=(0, 10))

            key_var = tk.StringVar(value=kb.get("key", ""))
            tk.Label(
                card,
                textvariable=key_var,
                bg=t["bg_input"],
                fg=t["text_main"],
                highlightbackground=t["border_strong"],
                highlightthickness=1,
                font=("Consolas", 9, "bold"),
                width=14,
                pady=3,
            ).pack(side="left", padx=(0, 6))

            rec_btn = tk.Button(
                card,
                text="กดปุ่ม...",
                bg=t["bg_card_hover"],
                fg=t["text_main"],
                activebackground=t["accent"],
                activeforeground=t["accent_fg"],
                relief="flat",
                bd=0,
                padx=9,
                pady=4,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
            )
            rec_btn.config(command=lambda i=idx, b=rec_btn: _start_recording(i, b))
            rec_btn.pack(side="left", padx=(0, 4))

            def _clear_slot(kv=key_var):
                kv.set("")
                _update_conflicts()

            self._make_btn(
                card,
                text="×",
                command=_clear_slot,
                bg=t["bg_card"],
                fg=t["text_sub"],
                hover_bg=t["danger_soft"],
                padx=7,
                pady=3,
                font=("Segoe UI", 8, "bold"),
            ).pack(side="left", padx=(0, 10))

            cur_eng_label = id_to_label.get(kb.get("engine_id", ""), eng_labels[0])
            eng_var = tk.StringVar(value=cur_eng_label)
            ttk.Combobox(
                card,
                textvariable=eng_var,
                values=eng_labels,
                state="readonly",
                style="Studio.TCombobox",
                font=("Segoe UI", 9),
            ).pack(side="left", fill="x", expand=True)

            slot_rows_state.append({
                "slot": int(kb["slot"]),
                "key_var": key_var,
                "eng_var": eng_var,
            })

        global_var = tk.BooleanVar(
            value=bool(self.config.data.get("settings", {}).get("global_hotkeys", True))
        )
        opt_row = tk.Frame(body, bg=t["bg_app"])
        opt_row.pack(fill="x", pady=(10, 2))
        tk.Checkbutton(
            opt_row,
            text="เปิดใช้ Global Hotkey (กดสลับเอนจินได้แม้กำลังโฟกัสหน้า Chess.com)",
            variable=global_var,
            bg=t["bg_app"],
            fg=t["text_main"],
            selectcolor=t["bg_input"],
            activebackground=t["bg_app"],
            activeforeground=t["text_main"],
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side="left")

        tk.Label(
            body,
            text="* หมายเหตุ: Global Hotkey รองรับปุ่มที่มี Ctrl / Alt หรือ F1–F12 เพื่อไม่ให้แย่งปุ่มพิมพ์ปกติ",
            bg=t["bg_app"],
            fg=t["text_muted"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(0, 4))

        conflict_lbl.pack(fill="x", pady=(2, 4))
        _update_conflicts()

        def _save_keybinds():
            _stop_recording()
            new_kbs: List[Dict[str, Any]] = []
            for row in slot_rows_state:
                new_kbs.append({
                    "slot": row["slot"],
                    "key": row["key_var"].get().strip(),
                    "engine_id": label_to_id.get(row["eng_var"].get(), ""),
                })
            self.config.data["settings"]["global_hotkeys"] = bool(global_var.get())
            self.config.set_keybinds(new_kbs)
            self._sync_hotkeys()
            self._render_engine_grid()
            asyncio.run_coroutine_threadsafe(self._broadcast(self._build_state_payload()), self.loop)
            if self.hotkey_mgr.failed_combos:
                self._show_toast(
                    f"บันทึกแล้ว (บางปุ่มถูกโปรแกรมอื่นใช้อยู่: {', '.join(self.hotkey_mgr.failed_combos)})",
                    is_warning=True,
                )
            else:
                self._show_toast("บันทึก Keybinds เรียบร้อยแล้ว")
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", _on_close_dlg)

        self._make_btn(
            foot,
            text="ยกเลิก",
            command=_on_close_dlg,
            bg=t["bg_card"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=14,
            pady=6,
        ).pack(side="right", padx=(8, 0))

        self._make_btn(
            foot,
            text="✓ บันทึกและใช้งาน",
            command=_save_keybinds,
            bg=t["accent"],
            fg=t["accent_fg"],
            hover_bg=t["accent_hover"],
            padx=16,
            pady=6,
        ).pack(side="right")

    def _is_active_engine_full_stockfish(self) -> bool:
        active = self.config.get_active_engine()
        if not active:
            return False
        combined = f"{active.get('name', '')} {active.get('path', '')}".lower()
        if "stockfish" not in combined or "fairy" in combined:
            return False
        opts = active.get("option_values", {})
        if opts.get("UCI_LimitStrength"):
            return False
        if active.get("search_mode") == "Nodes" and int(active.get("search_value", 0)) < 10000:
            return False
        return True

    def _build_mobile_state(self) -> Dict[str, Any]:
        active = self.config.get_active_engine()
        current_fen = self.engine_mgr.last_fen or self.ext_state.get("fen")
        if current_fen and self.mobile_remote.running and not self._is_active_engine_full_stockfish():
            try:
                self.loop.call_soon_threadsafe(self.eval_snapshot.schedule, str(current_fen))
            except RuntimeError:
                pass
        return {
            "ext_connected": len(self.clients) > 0,
            "active_engine_id": self.config.data.get("active_engine_id"),
            "active_engine_name": active.get("name", "-") if active else "-",
            "engines": [
                {"id": e.get("id"), "name": e.get("name"), "elo": e.get("elo")}
                for e in self.config.data.get("engines", [])
            ],
            "settings": {
                **self.config.data.get("settings", {}),
                "theme": self.theme_key,
            },
            "keybinds": self.config.get_keybinds(),
            "session_scheduler": self.config.get_session_scheduler_status(),
            "last_analysis": self.last_analysis_line,
            "eval_snapshot": self.eval_snapshot.get_public_state(),
            "ext": self.ext_state,
        }

    def _handle_mobile_command(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(data, dict):
            return {"ok": False, "error": "invalid_payload"}
        cmd_type = str(data.get("type", "")).strip()

        if cmd_type in (
            "select_engine",
            "update_settings",
            "update_session_scheduler",
            "session_shuffle",
            "session_record_result",
            "session_reset",
        ):
            asyncio.run_coroutine_threadsafe(
                self._handle_message(None, json.dumps(data)),
                self.loop,
            )
            return {"ok": True}

        if cmd_type in ("update_prefs", "set_auto_play", "stop_auto_play", "force_analyze"):
            relay = {"type": "remote_command", "command": data}
            asyncio.run_coroutine_threadsafe(self._broadcast(relay), self.loop)
            return {"ok": True}

        return {"ok": False, "error": "unknown_command"}

    def _open_mobile_remote_dialog(self):
        t = self.t
        dlg = tk.Toplevel(self.root)
        dlg.title("Mobile Remote Control")
        dlg.geometry("460x310")
        dlg.resizable(False, False)
        dlg.configure(bg=t["bg_panel"])
        dlg.transient(self.root)
        dlg.grab_set()

        header = tk.Frame(dlg, bg=t["bg_panel"])
        header.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(
            header,
            text="📱  Mobile Remote Control",
            bg=t["bg_panel"],
            fg=t["text_main"],
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        status_lbl = tk.Label(
            header,
            text="",
            bg=t["bg_panel"],
            fg=t["accent"],
            font=("Segoe UI", 9, "bold"),
        )
        status_lbl.pack(side="right")

        tk.Label(
            dlg,
            text="เปิด URL ด้านล่างจากมือถือที่ต่อ Wi-Fi เดียวกัน เพื่อควบคุมส่วนขยายแบบเรียลไทม์",
            bg=t["bg_panel"],
            fg=t["text_sub"],
            font=("Segoe UI", 9),
            wraplength=420,
            justify="left",
        ).pack(fill="x", padx=18, pady=(0, 10))

        card = tk.Frame(
            dlg,
            bg=t["bg_card"],
            highlightthickness=1,
            highlightbackground=t["border_subtle"],
        )
        card.pack(fill="x", padx=18, pady=(0, 12))

        url_var = tk.StringVar()
        pin_var = tk.StringVar()

        tk.Label(
            card,
            text="URL (รวม PIN แล้ว)",
            bg=t["bg_card"],
            fg=t["text_muted"],
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", padx=12, pady=(10, 2))
        url_entry = tk.Entry(
            card,
            textvariable=url_var,
            state="readonly",
            readonlybackground=t["bg_input"],
            fg=t["text_main"],
            relief="flat",
            font=("Consolas", 9),
        )
        url_entry.pack(fill="x", padx=12, pady=(0, 8))

        pin_row = tk.Frame(card, bg=t["bg_card"])
        pin_row.pack(fill="x", padx=12, pady=(0, 12))
        tk.Label(
            pin_row,
            text="PIN:",
            bg=t["bg_card"],
            fg=t["text_sub"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Label(
            pin_row,
            textvariable=pin_var,
            bg=t["bg_card"],
            fg=t["accent"],
            font=("Consolas", 13, "bold"),
        ).pack(side="left", padx=(6, 0))

        def _refresh_dialog():
            is_on = self.mobile_remote.running
            status_lbl.config(
                text="● เปิดอยู่" if is_on else "● ปิดอยู่",
                fg=t["accent"] if is_on else t["text_muted"],
            )
            toggle_btn.config(
                text="หยุด Remote Server" if is_on else "เปิดใช้งาน Remote Server",
                bg=t["danger"] if is_on else t["accent"],
                fg="#ffffff" if is_on else t["accent_fg"],
            )
            url_var.set(self.mobile_remote.get_url())
            pin_var.set(self.mobile_remote.pin)

        def _toggle_remote():
            if self.mobile_remote.running:
                self.mobile_remote.stop()
            else:
                ok = self.mobile_remote.start()
                if not ok:
                    messagebox.showerror(
                        "Mobile Remote",
                        f"ไม่สามารถเปิดพอร์ต {self.mobile_remote.port} ได้",
                        parent=dlg,
                    )
            _refresh_dialog()

        def _copy_url():
            self.root.clipboard_clear()
            self.root.clipboard_append(self.mobile_remote.get_url())
            self._show_toast("คัดลอกลิงก์ Mobile Remote แล้ว")

        def _regen_pin():
            new_pin = self.mobile_remote.regenerate_pin()
            self.config.data.setdefault("settings", {})["remote_pin"] = new_pin
            self.config.save()
            _refresh_dialog()
            self._show_toast("เปลี่ยน PIN ใหม่แล้ว")

        btn_row = tk.Frame(dlg, bg=t["bg_panel"])
        btn_row.pack(fill="x", padx=18, pady=(0, 8))

        toggle_btn = self._make_btn(
            btn_row,
            text="เปิดใช้งาน Remote Server",
            command=_toggle_remote,
            bg=t["accent"],
            fg=t["accent_fg"],
            hover_bg=t["accent_hover"],
            padx=12,
            pady=6,
            font=("Segoe UI", 9, "bold"),
        )
        toggle_btn.pack(side="left")

        self._make_btn(
            btn_row,
            text="คัดลอกลิงก์",
            command=_copy_url,
            bg=t["bg_card"],
            fg=t["text_main"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=10,
            pady=6,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right")

        self._make_btn(
            btn_row,
            text="เปลี่ยน PIN",
            command=_regen_pin,
            bg=t["bg_card"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=10,
            pady=6,
            font=("Segoe UI", 9),
        ).pack(side="right", padx=(0, 6))

        tk.Label(
            dlg,
            text="หมายเหตุ: หากมือถือเปิดไม่ได้ ให้ตรวจสอบ Windows Firewall (อนุญาตพอร์ต 8766 ใน Private Network)",
            bg=t["bg_panel"],
            fg=t["text_muted"],
            font=("Segoe UI", 8),
            wraplength=420,
            justify="left",
        ).pack(fill="x", padx=18, pady=(4, 0))

        _refresh_dialog()

    async def broadcast_analysis(self, payload: dict):
        await self._broadcast(payload)
        lines = payload.get("lines", [])
        top = lines[0] if lines else None
        if top:
            self.last_analysis_line = top
            score_str = (
                f"M{top['score']}"
                if top["score_type"] == "mate"
                else f"{top['score'] / 100:+.2f}"
            )
            self._update_status_line(top["move"], score_str, top["depth"])

    async def _broadcast(self, payload: dict):
        if not self.clients:
            return
        msg = json.dumps(payload)
        dead = set()
        for ws in list(self.clients):
            try:
                await ws.send(msg)
            except Exception:
                dead.add(ws)
        self.clients -= dead

    # ---------------------------------------------------------
    # Theme Helpers
    # ---------------------------------------------------------
    def _configure_ttk_styles(self):
        t = self.t
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "Studio.TCombobox",
            fieldbackground=t["bg_input"],
            background=t["bg_card"],
            foreground=t["text_main"],
            arrowcolor=t["text_sub"],
            bordercolor=t["border_subtle"],
            lightcolor=t["border_subtle"],
            darkcolor=t["border_subtle"],
            selectbackground=t["bg_input"],
            selectforeground=t["text_main"],
            padding=(6, 4),
        )
        style.map(
            "Studio.TCombobox",
            fieldbackground=[("readonly", t["bg_input"])],
            foreground=[("readonly", t["text_main"])],
            bordercolor=[("focus", t["accent"]), ("hover", t["border_strong"])],
            arrowcolor=[("hover", t["text_main"])],
        )

        # Match the dropdown listbox colors to the active theme
        self.root.option_add("*TCombobox*Listbox.background", t["bg_card"])
        self.root.option_add("*TCombobox*Listbox.foreground", t["text_main"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", t["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", t["accent_fg"])
        self.root.option_add("*TCombobox*Listbox.borderWidth", "0")

        style.configure(
            "Studio.Vertical.TScrollbar",
            gripcount=0,
            background=t["scroll_thumb"],
            darkcolor=t["scroll_thumb"],
            lightcolor=t["scroll_thumb"],
            troughcolor=t["scroll_trough"],
            bordercolor=t["scroll_trough"],
            arrowcolor=t["scroll_trough"],
            width=8,
        )
        style.map(
            "Studio.Vertical.TScrollbar",
            background=[("active", t["scroll_thumb_active"]), ("pressed", t["accent"])],
        )

    def _set_theme(self, theme_key: str, broadcast: bool = True):
        if theme_key not in THEMES or theme_key == self.theme_key:
            return
        self.theme_key = theme_key
        self.t = THEMES[theme_key]
        self.config.data.setdefault("settings", {})["theme"] = theme_key
        self.config.save()
        if hasattr(self, "search_var"):
            self.search_query = self.search_var.get()
        self._rebuild_gui_contents()
        if broadcast:
            asyncio.run_coroutine_threadsafe(self._broadcast(self._build_state_payload()), self.loop)

    def _apply_theme_safe(self, theme_key: str, broadcast: bool = False):
        if hasattr(self, "root"):
            self.root.after(0, lambda: self._set_theme(theme_key, broadcast=broadcast))

    # ---------------------------------------------------------
    # UI Helper Builders (Strictly Integer Fonts)
    # ---------------------------------------------------------
    def _make_btn(
        self,
        parent,
        text,
        command,
        bg=None,
        fg=None,
        hover_bg=None,
        padx=10,
        pady=5,
        font=("Segoe UI", 9, "bold"),
        border_color=None,
    ):
        t = self.t
        bg = bg if bg is not None else t["bg_card"]
        fg = fg if fg is not None else t["text_main"]
        hover_bg = hover_bg if hover_bg is not None else t["bg_card_hover"]

        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            highlightthickness=1 if border_color else 0,
            highlightbackground=border_color if border_color else bg,
            highlightcolor=t["accent"],
            padx=padx,
            pady=pady,
            font=font,
            cursor="hand2",
        )
        if hover_bg:
            btn.bind("<Enter>", lambda _e: btn.config(bg=hover_bg))
            btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
        return btn

    def _section_divider(self, parent, title: str, right_text: str = ""):
        t = self.t
        wrap = tk.Frame(parent, bg=t["bg_panel"])
        wrap.pack(fill="x", pady=(16, 8))

        tk.Frame(wrap, bg=t["accent"], width=3, height=13).pack(side="left", padx=(0, 8))
        tk.Label(
            wrap,
            text=title.upper(),
            bg=t["bg_panel"],
            fg=t["text_sub"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        tk.Frame(wrap, bg=t["border_subtle"], height=1).pack(
            side="left", fill="x", expand=True, padx=(10, 8 if right_text else 0)
        )

        if right_text:
            tk.Label(
                wrap,
                text=right_text,
                bg=t["bg_panel"],
                fg=t["text_muted"],
                font=("Segoe UI", 8),
            ).pack(side="right")

    def _build_gui(self):
        self.root = tk.Tk()
        self.root.title("Chess Engine Studio")
        self.root.geometry("1160x740")
        self.root.minsize(940, 620)
        self.root.bind("<KeyPress>", self._on_window_keypress)
        self._rebuild_gui_contents()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _rebuild_gui_contents(self):
        t = self.t
        if self._save_flash_job:
            try:
                self.root.after_cancel(self._save_flash_job)
            except Exception:
                pass
            self._save_flash_job = None

        for child in self.root.winfo_children():
            child.destroy()

        self.root.configure(bg=t["bg_app"])
        self._configure_ttk_styles()

        # Top Menu Bar (File / View / Theme / Help)
        menu_opts = dict(
            tearoff=0,
            bg=t["menu_bg"],
            fg=t["menu_fg"],
            activebackground=t["menu_active_bg"],
            activeforeground=t["menu_active_fg"],
            bd=0,
        )
        menubar = tk.Menu(self.root, **menu_opts)

        file_menu = tk.Menu(menubar, **menu_opts)
        file_menu.add_command(label="+ เพิ่มเอนจิน (.exe)...", command=self._add_engine_dialog)
        file_menu.add_command(label="📁 สแกนทั้งโฟลเดอร์...", command=self._scan_folder_dialog)
        file_menu.add_separator()
        file_menu.add_command(
            label="🖥 สร้างไอคอนบนหน้าจอ (Create Desktop Shortcut)",
            command=self._create_desktop_shortcut,
        )
        file_menu.add_separator()
        file_menu.add_command(label="ออกจากโปรแกรม", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, **menu_opts)
        view_menu.add_command(label="⌨ ตั้งค่า Keybinds (Engine Slots)...", command=self._open_keybinds_dialog)
        view_menu.add_command(label="📱 Mobile Remote Control...", command=self._open_mobile_remote_dialog)
        view_menu.add_separator()
        view_menu.add_command(label="แสดง / ซ่อน Log", command=self._toggle_log)
        view_menu.add_command(label="สแกนค่า UCI ของเอนจินใหม่", command=self._reprobe_selected_engine)
        menubar.add_cascade(label="View", menu=view_menu)

        theme_menu = tk.Menu(menubar, **menu_opts)
        for key, label in THEME_LABELS.items():
            prefix = "● " if key == self.theme_key else "    "
            theme_menu.add_command(
                label=f"{prefix}{label}",
                command=lambda k=key: self._set_theme(k, broadcast=True),
            )
        menubar.add_cascade(label="Theme", menu=theme_menu)

        help_menu = tk.Menu(menubar, **menu_opts)
        help_menu.add_command(label="วิธีใช้งานด่วน", command=self._show_help_dialog)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

        # Top Header Bar
        header = tk.Frame(self.root, bg=t["bg_panel"], padx=20, pady=12)
        header.pack(fill="x")
        tk.Frame(self.root, bg=t["border_subtle"], height=1).pack(fill="x")

        title_left = tk.Frame(header, bg=t["bg_panel"])
        title_left.pack(side="left")

        emblem = tk.Label(
            title_left,
            text="♞",
            bg=t["accent_soft"],
            fg=t["accent_soft_fg"],
            font=("Segoe UI", 16, "bold"),
            width=2,
            height=1,
            highlightbackground=t["accent"],
            highlightthickness=1,
            padx=4,
            pady=2,
        )
        emblem.pack(side="left", padx=(0, 12))

        brand_text = tk.Frame(title_left, bg=t["bg_panel"])
        brand_text.pack(side="left")
        tk.Label(
            brand_text,
            text="Chess Engine Studio",
            bg=t["bg_panel"],
            fg=t["text_main"],
            font=("Segoe UI", 14, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="Local UCI Engine Manager · Realtime Chess.com Sync",
            bg=t["bg_panel"],
            fg=t["text_muted"],
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(anchor="w")

        # Header Right Controls: Theme Picker + Scan + Shortcut + Connection Pill
        header_right = tk.Frame(header, bg=t["bg_panel"])
        header_right.pack(side="right")

        theme_wrap = tk.Frame(header_right, bg=t["bg_panel"])
        theme_wrap.pack(side="left", padx=(0, 10))
        tk.Label(
            theme_wrap,
            text="ธีม",
            bg=t["bg_panel"],
            fg=t["text_muted"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 5))

        self.theme_var = tk.StringVar(value=THEME_LABELS[self.theme_key])
        theme_combo = ttk.Combobox(
            theme_wrap,
            textvariable=self.theme_var,
            values=list(THEME_LABELS.values()),
            state="readonly",
            style="Studio.TCombobox",
            width=16,
            font=("Segoe UI", 8),
        )
        theme_combo.pack(side="left")
        theme_combo.bind("<<ComboboxSelected>>", self._on_theme_combo_change)

        self._make_btn(
            header_right,
            text="📱 Remote",
            command=self._open_mobile_remote_dialog,
            bg=t["bg_card"],
            fg=t["text_main"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=9,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 6))

        self._make_btn(
            header_right,
            text="⌨ Keybinds",
            command=self._open_keybinds_dialog,
            bg=t["bg_card"],
            fg=t["text_main"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 6))

        self._make_btn(
            header_right,
            text="📁 สแกนโฟลเดอร์",
            command=self._scan_folder_dialog,
            bg=t["bg_card"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=9,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 6))

        self._make_btn(
            header_right,
            text="🖥 ไอคอนหน้าจอ",
            command=self._create_desktop_shortcut,
            bg=t["bg_card"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=9,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 10))

        self.status_pill = tk.Label(
            header_right,
            text="● รอการเชื่อมต่อเบราว์เซอร์",
            bg=t["bg_card"],
            fg=t["text_sub"],
            highlightbackground=t["border_subtle"],
            highlightthickness=1,
            font=("Segoe UI", 8, "bold"),
            padx=11,
            pady=5,
        )
        self.status_pill.pack(side="left")

        # Main Split Body (Responsive Grid Layout)
        body = tk.Frame(self.root, bg=t["bg_app"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=47, uniform="main_split")
        body.columnconfigure(1, weight=53, uniform="main_split")
        body.rowconfigure(0, weight=1)

        # --- LEFT PANE (Engines Library) ---
        left_pane = tk.Frame(
            body,
            bg=t["bg_panel"],
            highlightbackground=t["border_subtle"],
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        left_pane.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        left_head = tk.Frame(left_pane, bg=t["bg_panel"])
        left_head.pack(fill="x", pady=(0, 10))

        tk.Label(
            left_head,
            text="ENGINES LIBRARY",
            bg=t["bg_panel"],
            fg=t["text_sub"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        self.engine_count_lbl = tk.Label(
            left_head,
            text="0",
            bg=t["bg_card"],
            fg=t["text_sub"],
            font=("Segoe UI", 8, "bold"),
            padx=7,
            pady=1,
        )
        self.engine_count_lbl.pack(side="left", padx=(8, 0))

        # Search + "+" Add Row
        search_row = tk.Frame(left_pane, bg=t["bg_panel"])
        search_row.pack(fill="x", pady=(0, 10))

        search_box = tk.Frame(
            search_row,
            bg=t["bg_input"],
            highlightbackground=t["border_subtle"],
            highlightthickness=1,
            padx=8,
            pady=4,
        )
        search_box.pack(side="left", fill="x", expand=True, padx=(0, 8))

        tk.Label(
            search_box,
            text="🔍",
            bg=t["bg_input"],
            fg=t["text_muted"],
            font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 6))

        self.search_var = tk.StringVar(value=self.search_query)
        self.search_var.trace_add("write", lambda *_: self._render_engine_grid())
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            bg=t["bg_input"],
            fg=t["text_main"],
            insertbackground=t["text_main"],
            relief="flat",
            font=("Segoe UI", 9),
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        clear_search = self._make_btn(
            search_box,
            text="×",
            command=lambda: self.search_var.set(""),
            bg=t["bg_input"],
            fg=t["text_muted"],
            hover_bg=t["bg_card_hover"],
            padx=5,
            pady=0,
            font=("Segoe UI", 9, "bold"),
        )
        clear_search.pack(side="right")

        self._make_btn(
            search_row,
            text="+ เพิ่มเอนจิน",
            command=self._add_engine_dialog,
            bg=t["accent"],
            fg=t["accent_fg"],
            hover_bg=t["accent_hover"],
            padx=12,
            pady=6,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right")

        # Scrollable 2-Column Engine Cards Canvas
        grid_wrap = tk.Frame(left_pane, bg=t["bg_panel"])
        grid_wrap.pack(fill="both", expand=True)

        self.grid_canvas = tk.Canvas(grid_wrap, bg=t["bg_panel"], highlightthickness=0, bd=0)
        grid_scroll = ttk.Scrollbar(
            grid_wrap,
            orient="vertical",
            command=self.grid_canvas.yview,
            style="Studio.Vertical.TScrollbar",
        )
        self.grid_inner = tk.Frame(self.grid_canvas, bg=t["bg_panel"])

        self.grid_inner.bind(
            "<Configure>",
            lambda _e: self.grid_canvas.configure(scrollregion=self.grid_canvas.bbox("all")),
        )
        self.grid_win = self.grid_canvas.create_window((0, 0), window=self.grid_inner, anchor="nw")
        self.grid_canvas.bind(
            "<Configure>",
            lambda e: self.grid_canvas.itemconfig(self.grid_win, width=e.width),
        )
        self.grid_canvas.configure(yscrollcommand=grid_scroll.set)

        self.grid_canvas.pack(side="left", fill="both", expand=True)
        grid_scroll.pack(side="right", fill="y", padx=(4, 0))

        # --- RIGHT PANE (Engine Settings Inspector) ---
        right_pane = tk.Frame(
            body,
            bg=t["bg_panel"],
            highlightbackground=t["border_subtle"],
            highlightthickness=1,
        )
        right_pane.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.insp_canvas = tk.Canvas(right_pane, bg=t["bg_panel"], highlightthickness=0, bd=0)
        insp_scroll = ttk.Scrollbar(
            right_pane,
            orient="vertical",
            command=self.insp_canvas.yview,
            style="Studio.Vertical.TScrollbar",
        )
        self.insp_inner = tk.Frame(self.insp_canvas, bg=t["bg_panel"], padx=20, pady=16)

        self.insp_inner.bind(
            "<Configure>",
            lambda _e: self.insp_canvas.configure(scrollregion=self.insp_canvas.bbox("all")),
        )
        self.insp_win = self.insp_canvas.create_window((0, 0), window=self.insp_inner, anchor="nw")
        self.insp_canvas.bind(
            "<Configure>",
            lambda e: self.insp_canvas.itemconfig(self.insp_win, width=e.width),
        )
        self.insp_canvas.configure(yscrollcommand=insp_scroll.set)

        self.insp_canvas.pack(side="left", fill="both", expand=True)
        insp_scroll.pack(side="right", fill="y", padx=(0, 2))

        self._bind_mousewheel(self.grid_canvas)
        self._bind_mousewheel(self.insp_canvas)

        # Bottom Status Footer
        tk.Frame(self.root, bg=t["border_subtle"], height=1).pack(fill="x")
        footer = tk.Frame(self.root, bg=t["bg_panel"], padx=20, pady=8)
        footer.pack(fill="x")

        live_wrap = tk.Frame(footer, bg=t["bg_panel"])
        live_wrap.pack(side="left")

        self.live_dot = tk.Label(
            live_wrap,
            text="●",
            bg=t["bg_panel"],
            fg=t["accent"],
            font=("Segoe UI", 9),
        )
        self.live_dot.pack(side="left", padx=(0, 6))

        self.live_lbl = tk.Label(
            live_wrap,
            text="พร้อมวิเคราะห์ · เปิดหน้า Chess.com เพื่อเริ่มใช้งาน",
            bg=t["bg_panel"],
            fg=t["text_sub"],
            font=("Segoe UI", 9, "bold"),
        )
        self.live_lbl.pack(side="left")

        footer_right = tk.Frame(footer, bg=t["bg_panel"])
        footer_right.pack(side="right")

        self.clear_log_btn = self._make_btn(
            footer_right,
            text="ล้าง Log",
            command=self._clear_log,
            bg=t["bg_panel"],
            fg=t["text_muted"],
            hover_bg=t["bg_card"],
            padx=8,
            pady=2,
            font=("Segoe UI", 8),
        )
        self.toggle_log_btn = self._make_btn(
            footer_right,
            text="ซ่อน Log" if self.log_visible else "ดู Log",
            command=self._toggle_log,
            bg=t["bg_card"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=10,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        )
        self.toggle_log_btn.pack(side="right")
        if self.log_visible:
            self.clear_log_btn.pack(side="right", padx=(0, 6))

        self.log_frame = tk.Frame(self.root, bg=t["bg_app"], padx=18, pady=8)
        log_border = tk.Frame(
            self.log_frame,
            bg=t["bg_log"],
            highlightbackground=t["border_subtle"],
            highlightthickness=1,
        )
        log_border.pack(fill="both", expand=True)
        self.log_text = tk.Text(
            log_border,
            height=6,
            bg=t["bg_log"],
            fg="#cbd5e1",
            insertbackground="#cbd5e1",
            font=("Consolas", 8),
            state="normal",
            borderwidth=0,
            padx=10,
            pady=6,
        )
        self.log_text.pack(fill="both", expand=True)
        if self.log_buffer:
            self.log_text.insert(tk.END, "\n".join(self.log_buffer) + "\n")
            self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

        if self.log_visible:
            self.log_frame.pack(fill="x")

        # Restore live connection/analysis state
        self._apply_client_count_ui(len(self.clients))
        if self.last_analysis_info:
            m, sc, dp = self.last_analysis_info
            self.live_lbl.config(
                text=f"ตาเดินแนะนำ: {m}   ·   คะแนน: {sc}   ·   Depth {dp}",
                fg=t["accent_soft_fg"],
            )

        self._render_engine_grid()
        self._render_inspector()

    def _on_theme_combo_change(self, _event=None):
        chosen_label = self.theme_var.get()
        for key, label in THEME_LABELS.items():
            if label == chosen_label:
                self.root.after(0, lambda k=key: self._set_theme(k, broadcast=True))
                return

    def _bind_mousewheel(self, canvas: tk.Canvas):
        def _on_wheel(event):
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

    # ---------------------------------------------------------
    # Left Pane: 2-Column Engine Cards Grid
    # ---------------------------------------------------------
    def _render_engine_grid(self):
        t = self.t
        is_light = self.theme_key == "pearl"
        for w in self.grid_inner.winfo_children():
            w.destroy()

        query = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        all_engines = self.config.data["engines"]
        engines = [
            e for e in all_engines
            if not query or query in e["name"].lower() or query in os.path.basename(e["path"]).lower()
        ]
        if hasattr(self, "engine_count_lbl"):
            label = f"{len(engines)}/{len(all_engines)}" if query else str(len(all_engines))
            self.engine_count_lbl.config(text=label)

        active_id = self.config.data.get("active_engine_id")

        if not engines:
            empty = tk.Frame(
                self.grid_inner,
                bg=t["bg_card"],
                highlightbackground=t["border_subtle"],
                highlightthickness=1,
                padx=20,
                pady=32,
            )
            empty.pack(fill="x", pady=8)
            tk.Label(
                empty,
                text="♞",
                bg=t["bg_card"],
                fg=t["accent"],
                font=("Segoe UI", 24),
            ).pack(pady=(0, 6))
            tk.Label(
                empty,
                text="ไม่พบเอนจินที่ตรงเงื่อนไข" if query else "ยังไม่มีเอนจินในรายการ",
                bg=t["bg_card"],
                fg=t["text_main"],
                font=("Segoe UI", 11, "bold"),
            ).pack()
            tk.Label(
                empty,
                text="ลองล้างคำค้นหา หรือกดปุ่ม '+ เพิ่มเอนจิน' เพื่อเพิ่มไฟล์ .exe",
                bg=t["bg_card"],
                fg=t["text_sub"],
                font=("Segoe UI", 9),
                wraplength=320,
            ).pack(pady=(4, 14))
            if not query:
                self._make_btn(
                    empty,
                    text="+ เพิ่มเอนจิน (.exe)",
                    command=self._add_engine_dialog,
                    bg=t["accent"],
                    fg=t["accent_fg"],
                    hover_bg=t["accent_hover"],
                    padx=14,
                    pady=6,
                ).pack()
            return

        self.grid_inner.columnconfigure(0, weight=1, uniform="cards")
        self.grid_inner.columnconfigure(1, weight=1, uniform="cards")

        for idx, eng in enumerate(engines):
            r = idx // 2
            c = idx % 2
            is_selected = eng["id"] == self.selected_engine_id
            is_active = eng["id"] == active_id

            card_bg = t["bg_card"]
            border_col = t["accent"] if is_selected else (t["border_strong"] if is_active else t["border_subtle"])
            card = tk.Frame(
                self.grid_inner,
                bg=card_bg,
                highlightbackground=border_col,
                highlightthickness=2 if is_selected else 1,
                padx=12,
                pady=11,
                cursor="hand2",
            )
            card.grid(row=r, column=c, sticky="nsew", padx=5, pady=5)

            # Top Row: Icon Badge + Name + Active Pill
            top_row = tk.Frame(card, bg=card_bg)
            top_row.pack(fill="x")

            sym, fg_col, bg_col = get_engine_badge_style(eng["name"], is_light=is_light)
            badge = tk.Label(
                top_row,
                text=sym,
                bg=bg_col,
                fg=fg_col,
                font=("Segoe UI", 12, "bold"),
                width=3,
                height=1,
                pady=3,
            )
            badge.pack(side="left", padx=(0, 10))

            name_col = tk.Frame(top_row, bg=card_bg)
            name_col.pack(side="left", fill="x", expand=True)

            title_line = tk.Frame(name_col, bg=card_bg)
            title_line.pack(fill="x")
            disp_name = eng["name"]
            if len(disp_name) > 18:
                disp_name = disp_name[:16] + "…"
            tk.Label(
                title_line,
                text=disp_name,
                bg=card_bg,
                fg=t["text_main"],
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            ).pack(side="left")

            if is_active:
                tk.Label(
                    title_line,
                    text="● ON",
                    bg=t["accent_soft"],
                    fg=t["accent_soft_fg"],
                    font=("Segoe UI", 7, "bold"),
                    padx=5,
                    pady=1,
                ).pack(side="right")

            exe_name = os.path.basename(eng["path"])
            if len(exe_name) > 25:
                exe_name = exe_name[:22] + "…"
            exe_line = tk.Frame(name_col, bg=card_bg)
            exe_line.pack(fill="x")
            tk.Label(
                exe_line,
                text=exe_name,
                bg=card_bg,
                fg=t["text_muted"],
                font=("Segoe UI", 8),
                anchor="w",
            ).pack(side="left")

            slot_badges = self._get_engine_slot_badges(eng["id"])
            if slot_badges:
                tk.Label(
                    exe_line,
                    text=f"⌨ {slot_badges[0]}",
                    bg=t["bg_input"],
                    fg=t["accent_secondary"],
                    highlightbackground=t["border_strong"],
                    highlightthickness=1,
                    font=("Consolas", 7, "bold"),
                    padx=4,
                    pady=0,
                ).pack(side="right")

            # Subtle divider inside card
            tk.Frame(card, bg=t["border_subtle"], height=1).pack(fill="x", pady=(10, 8))

            # Bottom Metrics Row: ELO | SEARCH | VERSION
            bot_row = tk.Frame(card, bg=card_bg)
            bot_row.pack(fill="x")

            elo_box = tk.Frame(bot_row, bg=card_bg)
            elo_box.pack(side="left")
            tk.Label(elo_box, text="ELO", bg=card_bg, fg=t["text_muted"], font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(
                elo_box,
                text=str(eng.get("elo", 3000)),
                bg=card_bg,
                fg=t["text_main"],
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")

            ver_box = tk.Frame(bot_row, bg=card_bg)
            ver_box.pack(side="right")
            tk.Label(ver_box, text="VER", bg=card_bg, fg=t["text_muted"], font=("Segoe UI", 7, "bold")).pack(anchor="e")
            tk.Label(
                ver_box,
                text=str(eng.get("version", "?")),
                bg=card_bg,
                fg=t["text_sub"],
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="e")

            mode_box = tk.Frame(bot_row, bg=card_bg)
            mode_box.pack(side="left", padx=(14, 0))
            tk.Label(mode_box, text="LIMIT", bg=card_bg, fg=t["text_muted"], font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(
                mode_box,
                text=format_search_summary(eng),
                bg=card_bg,
                fg=t["accent_secondary"],
                font=("Segoe UI", 8, "bold"),
            ).pack(anchor="w")

            self._bind_card_interactions(card, eng["id"], is_selected, border_col)

    def _bind_card_interactions(self, card: tk.Frame, engine_id: str, is_selected: bool, base_border: str):
        hover_border = self.t["accent"] if is_selected else self.t["border_strong"]

        def _enter(_e):
            if card.winfo_exists():
                card.config(highlightbackground=hover_border)

        def _leave(_e):
            if card.winfo_exists():
                card.config(highlightbackground=base_border)

        def _bind_rec(widget):
            widget.bind("<Button-1>", lambda _e, eid=engine_id: self._select_and_activate_engine(eid))
            widget.bind("<Enter>", _enter)
            widget.bind("<Leave>", _leave)
            for child in widget.winfo_children():
                _bind_rec(child)

        _bind_rec(card)

    def _select_and_activate_engine(self, engine_id: str):
        self.selected_engine_id = engine_id
        asyncio.run_coroutine_threadsafe(
            self._switch_engine_with_notify(engine_id, source="studio"),
            self.loop,
        )

    # ---------------------------------------------------------
    # Right Pane: Modern Settings Inspector
    # ---------------------------------------------------------
    def _styled_entry(self, parent, textvariable, width=None, fg=None, font=("Segoe UI", 9)):
        t = self.t
        kwargs: Dict[str, Any] = dict(
            textvariable=textvariable,
            bg=t["bg_input"],
            fg=fg or t["text_main"],
            insertbackground=t["text_main"],
            relief="flat",
            highlightbackground=t["border_subtle"],
            highlightcolor=t["accent"],
            highlightthickness=1,
            font=font,
        )
        if width is not None:
            kwargs["width"] = width
        return tk.Entry(parent, **kwargs)

    def _styled_spinbox(self, parent, from_, to, textvariable, font=("Segoe UI", 9)):
        t = self.t
        return tk.Spinbox(
            parent,
            from_=from_,
            to=to,
            textvariable=textvariable,
            bg=t["bg_input"],
            fg=t["text_main"],
            insertbackground=t["text_main"],
            buttonbackground=t["bg_card_hover"],
            activebackground=t["accent"],
            relief="flat",
            highlightbackground=t["border_subtle"],
            highlightcolor=t["accent"],
            highlightthickness=1,
            font=font,
        )

    def _render_inspector(self):
        t = self.t
        is_light = self.theme_key == "pearl"
        for w in self.insp_inner.winfo_children():
            w.destroy()
        self.inspector_vars.clear()
        self.option_widget_vars.clear()

        eng = self.config.get_engine(self.selected_engine_id)
        if not eng:
            empty = tk.Frame(self.insp_inner, bg=t["bg_panel"])
            empty.pack(fill="both", expand=True, pady=70)
            tk.Label(empty, text="⚙", bg=t["bg_panel"], fg=t["text_muted"], font=("Segoe UI", 28)).pack(pady=(0, 8))
            tk.Label(
                empty,
                text="เลือกเอนจินทางด้านซ้าย",
                bg=t["bg_panel"],
                fg=t["text_main"],
                font=("Segoe UI", 12, "bold"),
            ).pack()
            tk.Label(
                empty,
                text="เพื่อปรับแต่ง Personality, ELO, Search Limit, Threads และ Hash",
                bg=t["bg_panel"],
                fg=t["text_sub"],
                font=("Segoe UI", 9),
                wraplength=360,
            ).pack(pady=(4, 0))
            return

        is_active = eng["id"] == self.config.data.get("active_engine_id")

        # Hero Summary Card for Selected Engine
        hero = tk.Frame(
            self.insp_inner,
            bg=t["bg_card"],
            highlightbackground=t["accent"] if is_active else t["border_subtle"],
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        hero.pack(fill="x", pady=(0, 4))

        hero_top = tk.Frame(hero, bg=t["bg_card"])
        hero_top.pack(fill="x")

        sym, fg_col, bg_col = get_engine_badge_style(eng["name"], is_light=is_light)
        tk.Label(
            hero_top,
            text=sym,
            bg=bg_col,
            fg=fg_col,
            font=("Segoe UI", 16, "bold"),
            width=3,
            pady=4,
        ).pack(side="left", padx=(0, 12))

        hero_info = tk.Frame(hero_top, bg=t["bg_card"])
        hero_info.pack(side="left", fill="x", expand=True)
        tk.Label(
            hero_info,
            text=eng["name"],
            bg=t["bg_card"],
            fg=t["text_main"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            hero_info,
            text=os.path.basename(eng["path"]),
            bg=t["bg_card"],
            fg=t["text_muted"],
            font=("Consolas", 8),
            anchor="w",
        ).pack(fill="x")

        hero_actions = tk.Frame(hero, bg=t["bg_card"])
        hero_actions.pack(fill="x", pady=(10, 0))

        if is_active:
            tk.Label(
                hero_actions,
                text="● กำลังใช้งานกับ Chess.com",
                bg=t["accent_soft"],
                fg=t["accent_soft_fg"],
                font=("Segoe UI", 8, "bold"),
                padx=10,
                pady=4,
            ).pack(side="left")
        else:
            self._make_btn(
                hero_actions,
                text="⚡ ใช้เอนจินนี้",
                command=lambda eid=eng["id"]: self._select_and_activate_engine(eid),
                bg=t["accent"],
                fg=t["accent_fg"],
                hover_bg=t["accent_hover"],
                padx=12,
                pady=4,
                font=("Segoe UI", 8, "bold"),
            ).pack(side="left")

        self._make_btn(
            hero_actions,
            text="ลบเอนจิน",
            command=lambda e=eng: self._remove_engine(e),
            bg=t["danger_soft"],
            fg=t["danger"],
            hover_bg=t["danger_soft"],
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right")

        self._make_btn(
            hero_actions,
            text="↺ คืนค่าเริ่มต้น",
            command=self._reset_selected_defaults,
            bg=t["bg_panel"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=9,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right", padx=(0, 6))

        self._make_btn(
            hero_actions,
            text="↻ สแกน UCI",
            command=self._reprobe_selected_engine,
            bg=t["bg_panel"],
            fg=t["text_sub"],
            hover_bg=t["bg_card_hover"],
            border_color=t["border_subtle"],
            padx=9,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right", padx=(0, 6))

        # --- SECTION 1: General settings ---
        self._section_divider(self.insp_inner, "General settings")

        gen_row1 = tk.Frame(self.insp_inner, bg=t["bg_panel"])
        gen_row1.pack(fill="x", pady=(0, 10))

        name_box = tk.Frame(gen_row1, bg=t["bg_panel"])
        name_box.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(name_box, text="Display Name", bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        name_var = tk.StringVar(value=eng["name"])
        self.inspector_vars["name"] = name_var
        self._styled_entry(name_box, name_var).pack(fill="x", ipady=5, ipadx=6)

        ver_box = tk.Frame(gen_row1, bg=t["bg_panel"])
        ver_box.pack(side="left", padx=(0, 10))
        tk.Label(ver_box, text="Version", bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        ver_var = tk.StringVar(value=str(eng.get("version", "?")))
        self.inspector_vars["version"] = ver_var
        self._styled_entry(ver_box, ver_var, width=10, fg=t["text_sub"]).pack(ipady=5, ipadx=6)

        elo_box = tk.Frame(gen_row1, bg=t["bg_panel"])
        elo_box.pack(side="right")
        tk.Label(elo_box, text="ELO", bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        elo_var = tk.IntVar(value=int(eng.get("elo", 3000)))
        self.inspector_vars["elo"] = elo_var
        self._styled_spinbox(elo_box, 100, 4500, elo_var).pack(ipady=4, ipadx=6)

        # --- SECTION 2: Search settings ---
        self._section_divider(self.insp_inner, "Search settings")

        search_cfg_row = tk.Frame(self.insp_inner, bg=t["bg_panel"])
        search_cfg_row.pack(fill="x", pady=(0, 4))
        search_cfg_row.columnconfigure(0, weight=1, uniform="srow")
        search_cfg_row.columnconfigure(1, weight=1, uniform="srow")

        mode_cell = tk.Frame(search_cfg_row, bg=t["bg_panel"])
        mode_cell.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tk.Label(mode_cell, text="Mode", bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        mode_var = tk.StringVar(value=eng.get("search_mode", "Depth"))
        self.inspector_vars["search_mode"] = mode_var
        ttk.Combobox(
            mode_cell,
            textvariable=mode_var,
            values=["Depth", "Time", "Nodes"],
            state="readonly",
            style="Studio.TCombobox",
            font=("Segoe UI", 9),
        ).pack(fill="x")

        val_cell = tk.Frame(search_cfg_row, bg=t["bg_panel"])
        val_cell.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        tk.Label(val_cell, text="Value (Depth / Sec / Nodes)", bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        sval_var = tk.IntVar(value=int(eng.get("search_value", 16)))
        self.inspector_vars["search_value"] = sval_var
        self._styled_spinbox(val_cell, 1, 10000000, sval_var).pack(fill="x", ipady=4, ipadx=6)

        # --- SECTION 3: Advanced settings (Dynamic UCI Options) ---
        uci_opts = eng.get("uci_options", [])
        opt_vals = eng.get("option_values", {})

        if not uci_opts:
            uci_opts = [
                {"name": "Hash", "type": "spin", "default": 128, "min": 1, "max": 4096},
                {"name": "Threads", "type": "spin", "default": 2, "min": 1, "max": 32},
                {"name": "MultiPV", "type": "spin", "default": 2, "min": 1, "max": 5},
            ]

        self._section_divider(self.insp_inner, "Advanced UCI options", f"{len(uci_opts)} options")

        spin_opts = [o for o in uci_opts if o["type"] == "spin"]
        combo_opts = [o for o in uci_opts if o["type"] == "combo"]
        string_opts = [o for o in uci_opts if o["type"] == "string"]
        check_opts = [o for o in uci_opts if o["type"] == "check"]
        button_opts = [o for o in uci_opts if o["type"] == "button"]

        # 3A. 2-Column Spinbox Grid
        if spin_opts:
            spin_grid = tk.Frame(self.insp_inner, bg=t["bg_panel"])
            spin_grid.pack(fill="x", pady=(0, 6))
            spin_grid.columnconfigure(0, weight=1, uniform="sp")
            spin_grid.columnconfigure(1, weight=1, uniform="sp")

            for idx, opt in enumerate(spin_opts):
                r = idx // 2
                c = idx % 2
                cell = tk.Frame(spin_grid, bg=t["bg_panel"])
                cell.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 8, 8 if c == 0 else 0), pady=4)

                tk.Label(cell, text=opt["name"], bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
                    anchor="w", pady=(0, 2)
                )
                cur = opt_vals.get(opt["name"], opt.get("default", 0))
                var = tk.IntVar(value=int(cur))
                self.option_widget_vars[opt["name"]] = ("spin", var)

                self._styled_spinbox(
                    cell,
                    int(opt.get("min", -100000)),
                    int(opt.get("max", 100000)),
                    var,
                ).pack(fill="x", ipady=4, ipadx=6)

        # 3B. Combo Dropdown Options
        if combo_opts:
            combo_grid = tk.Frame(self.insp_inner, bg=t["bg_panel"])
            combo_grid.pack(fill="x", pady=(0, 6))
            combo_grid.columnconfigure(0, weight=1, uniform="cb")
            combo_grid.columnconfigure(1, weight=1, uniform="cb")

            for idx, opt in enumerate(combo_opts):
                r = idx // 2
                c = idx % 2
                cell = tk.Frame(combo_grid, bg=t["bg_panel"])
                cell.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 8, 8 if c == 0 else 0), pady=4)

                tk.Label(cell, text=opt["name"], bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
                    anchor="w", pady=(0, 2)
                )
                cur = str(opt_vals.get(opt["name"], opt.get("default", "")))
                var = tk.StringVar(value=cur)
                self.option_widget_vars[opt["name"]] = ("combo", var)

                ttk.Combobox(
                    cell,
                    textvariable=var,
                    values=opt.get("vars", [cur]),
                    state="readonly",
                    style="Studio.TCombobox",
                    font=("Segoe UI", 9),
                ).pack(fill="x")

        # 3C. String / File Options
        for opt in string_opts:
            row = tk.Frame(self.insp_inner, bg=t["bg_panel"])
            row.pack(fill="x", pady=5)

            tk.Label(row, text=opt["name"], bg=t["bg_panel"], fg=t["text_sub"], font=("Segoe UI", 8, "bold")).pack(
                anchor="w", pady=(0, 2)
            )
            input_line = tk.Frame(row, bg=t["bg_panel"])
            input_line.pack(fill="x")

            cur = str(opt_vals.get(opt["name"], opt.get("default", "")))
            var = tk.StringVar(value=cur)
            self.option_widget_vars[opt["name"]] = ("string", var)

            self._styled_entry(input_line, var, font=("Consolas", 9)).pack(
                side="left", fill="x", expand=True, ipady=5, ipadx=6
            )

            low_opt = opt["name"].lower()
            is_path_opt = any(k in low_opt for k in ("file", "path", "weights", "book", "syzygy", "nnue", "eval"))
            if is_path_opt:
                self._make_btn(
                    input_line,
                    text="…",
                    command=lambda v=var, oname=opt["name"]: self._browse_option_file(v, oname),
                    bg=t["bg_card"],
                    fg=t["text_main"],
                    hover_bg=t["accent"],
                    border_color=t["border_subtle"],
                    padx=9,
                    pady=4,
                    font=("Segoe UI", 9, "bold"),
                ).pack(side="left", padx=(5, 0))

            self._make_btn(
                input_line,
                text="×",
                command=lambda v=var: v.set(""),
                bg=t["bg_card"],
                fg=t["text_sub"],
                hover_bg=t["danger_soft"],
                border_color=t["border_subtle"],
                padx=8,
                pady=4,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", padx=(4, 0))

        # 3D. 2-Column Checkboxes
        if check_opts:
            chk_card = tk.Frame(
                self.insp_inner,
                bg=t["bg_card"],
                highlightbackground=t["border_subtle"],
                highlightthickness=1,
                padx=10,
                pady=8,
            )
            chk_card.pack(fill="x", pady=(10, 6))
            chk_card.columnconfigure(0, weight=1, uniform="ck")
            chk_card.columnconfigure(1, weight=1, uniform="ck")

            for idx, opt in enumerate(check_opts):
                r = idx // 2
                c = idx % 2
                cur = bool(opt_vals.get(opt["name"], opt.get("default", False)))
                var = tk.BooleanVar(value=cur)
                self.option_widget_vars[opt["name"]] = ("check", var)

                cb = tk.Checkbutton(
                    chk_card,
                    text=opt["name"],
                    variable=var,
                    bg=t["bg_card"],
                    fg=t["text_main"],
                    selectcolor=t["bg_input"],
                    activebackground=t["bg_card"],
                    activeforeground=t["text_main"],
                    font=("Segoe UI", 9),
                    anchor="w",
                    cursor="hand2",
                )
                cb.grid(row=r, column=c, sticky="w", pady=2, padx=(0 if c == 0 else 8, 0))

        # 3E. UCI Action Buttons
        if button_opts:
            btn_row = tk.Frame(self.insp_inner, bg=t["bg_panel"])
            btn_row.pack(fill="x", pady=(6, 6))
            for opt in button_opts:
                self._make_btn(
                    btn_row,
                    text=opt["name"],
                    command=lambda bname=opt["name"]: asyncio.run_coroutine_threadsafe(
                        self.engine_mgr.trigger_uci_button(bname), self.loop
                    ),
                    bg=t["bg_card"],
                    fg=t["text_sub"],
                    hover_bg=t["bg_card_hover"],
                    border_color=t["border_subtle"],
                    padx=11,
                    pady=5,
                    font=("Segoe UI", 8, "bold"),
                ).pack(side="left", padx=(0, 6))

        # Bottom Save & Apply Button
        save_bar = tk.Frame(self.insp_inner, bg=t["bg_panel"])
        save_bar.pack(fill="x", pady=(18, 10))

        self.save_btn = self._make_btn(
            save_bar,
            text="✓  บันทึกและใช้งานการตั้งค่านี้ (Save & Apply)",
            command=self._save_inspector_settings,
            bg=t["accent"],
            fg=t["accent_fg"],
            hover_bg=t["accent_hover"],
            padx=16,
            pady=9,
            font=("Segoe UI", 10, "bold"),
        )
        self.save_btn.pack(fill="x")

    def _browse_option_file(self, target_var: tk.StringVar, opt_name: str):
        eng = self.config.get_engine(self.selected_engine_id)
        init_dir = os.path.dirname(eng["path"]) if eng else os.getcwd()
        chosen = filedialog.askopenfilename(
            title=f"เลือกไฟล์สำหรับ {opt_name}",
            initialdir=init_dir,
            filetypes=[
                ("All Files", "*.*"),
                ("Text / Personality (*.txt)", "*.txt"),
                ("Weights / NNUE", "*.pb;*.pb.gz;*.nnue"),
            ],
        )
        if chosen:
            target_var.set(chosen)

    def _save_inspector_settings(self):
        eng = self.config.get_engine(self.selected_engine_id)
        if not eng:
            return

        try:
            new_name = self.inspector_vars["name"].get().strip()
            if new_name:
                eng["name"] = new_name
            eng["version"] = self.inspector_vars["version"].get().strip() or "?"
            eng["elo"] = int(self.inspector_vars["elo"].get())
            eng["search_mode"] = self.inspector_vars["search_mode"].get()
            eng["search_value"] = max(1, int(self.inspector_vars["search_value"].get()))

            ov = eng.setdefault("option_values", {})
            for opt_name, (otype, var) in self.option_widget_vars.items():
                if otype == "spin":
                    ov[opt_name] = int(var.get())
                elif otype == "check":
                    ov[opt_name] = bool(var.get())
                else:
                    ov[opt_name] = str(var.get())

            if eng["id"] == self.config.data.get("active_engine_id"):
                if "MultiPV" in ov:
                    self.config.data["settings"]["multipv"] = int(ov["MultiPV"])
                if eng["search_mode"] == "Depth":
                    self.config.data["settings"]["depth"] = int(eng["search_value"])

            self.config.save()
            self._render_engine_grid()
            self.log(f"Saved settings for {eng['name']}")
            self._flash_save_feedback(eng["name"])
            asyncio.run_coroutine_threadsafe(self._apply_and_broadcast(), self.loop)
        except Exception as e:
            messagebox.showerror("ค่าไม่ถูกต้อง", f"กรุณาตรวจสอบตัวเลขที่กรอก:\n{e}")

    def _flash_save_feedback(self, eng_name: str):
        t = self.t
        if hasattr(self, "live_lbl") and self.live_lbl.winfo_exists():
            self.live_lbl.config(
                text=f"✓ บันทึกและใช้งานค่าของ {eng_name} เรียบร้อยแล้ว",
                fg=t["accent_soft_fg"],
            )
        if hasattr(self, "save_btn") and self.save_btn.winfo_exists():
            self.save_btn.config(text="✓  บันทึกแล้ว!")
            if self._save_flash_job:
                try:
                    self.root.after_cancel(self._save_flash_job)
                except Exception:
                    pass
            self._save_flash_job = self.root.after(1500, self._restore_save_btn)

    def _restore_save_btn(self):
        self._save_flash_job = None
        if hasattr(self, "save_btn") and self.save_btn.winfo_exists():
            self.save_btn.config(text="✓  บันทึกและใช้งานการตั้งค่านี้ (Save & Apply)")

    def _reset_selected_defaults(self):
        eng = self.config.get_engine(self.selected_engine_id)
        if not eng:
            return
        for opt in eng.get("uci_options", []):
            if opt["type"] != "button":
                eng["option_values"][opt["name"]] = opt.get("default")
        self.config.save()
        self._render_inspector()
        asyncio.run_coroutine_threadsafe(self._apply_and_broadcast(), self.loop)

    def _reprobe_selected_engine(self):
        eng = self.config.get_engine(self.selected_engine_id)
        if not eng:
            return
        info = probe_uci_engine_sync(eng["path"])
        if info.get("uci_options"):
            eng["uci_options"] = info["uci_options"]
            for opt in info["uci_options"]:
                if opt["type"] != "button":
                    eng["option_values"].setdefault(opt["name"], opt.get("default"))
            if info.get("version") and info["version"] != "?":
                eng["version"] = info["version"]
            self.config.save()
            self._render_engine_grid()
            self._render_inspector()
            messagebox.showinfo(
                "สำเร็จ",
                f"อัปเดตตัวเลือก UCI ของ {eng['name']} เรียบร้อยแล้ว ({len(info['uci_options'])} ตัวเลือก)",
            )

    # ---------------------------------------------------------
    # Add / Scan / Remove Engines
    # ---------------------------------------------------------
    def _add_engine_dialog(self):
        if os.name == "nt":
            filetypes = [("โปรแกรมเอนจิน (*.exe)", "*.exe"), ("ไฟล์ทั้งหมด", "*.*")]
        else:
            filetypes = [("Executable / Engine", "*"), ("All files", "*.*")]
        paths = filedialog.askopenfilenames(title="เลือกไฟล์เอนจินหมากรุก (.exe)", filetypes=filetypes)
        if not paths:
            return
        for p in paths:
            eng = self.config.add_engine(prettify_engine_name(p), p)
            self.selected_engine_id = eng["id"]
            self.log(f"Added engine: {eng['name']} ({len(eng.get('uci_options', []))} UCI options)")

        self._render_engine_grid()
        self._render_inspector()
        if self.selected_engine_id:
            asyncio.run_coroutine_threadsafe(self._activate_and_broadcast(self.selected_engine_id), self.loop)

    def _scan_folder_dialog(self):
        folder = filedialog.askdirectory(title="เลือกโฟลเดอร์ที่เก็บไฟล์เอนจิน")
        if not folder:
            return
        found = []
        for root_dir, _dirs, files in os.walk(folder):
            for fn in files:
                low = fn.lower()
                if os.name == "nt" and not low.endswith(".exe"):
                    continue
                if any(k in low for k in ("unins", "setup", "install", "crash", "updater")):
                    continue
                found.append(os.path.join(root_dir, fn))

        if not found:
            messagebox.showinfo("ไม่พบเอนจิน", "ไม่พบไฟล์เอนจิน (.exe) ในโฟลเดอร์ที่เลือก")
            return

        for p in found:
            eng = self.config.add_engine(prettify_engine_name(p), p)
            self.selected_engine_id = eng["id"]

        self._render_engine_grid()
        self._render_inspector()
        if self.selected_engine_id:
            asyncio.run_coroutine_threadsafe(self._activate_and_broadcast(self.selected_engine_id), self.loop)
        messagebox.showinfo("เพิ่มสำเร็จ", f"เพิ่มและอ่านค่า UCI เอนจินเรียบร้อย {len(found)} รายการ")

    def _remove_engine(self, engine: dict):
        self.config.remove_engine(engine["id"])
        self.selected_engine_id = self.config.data.get("active_engine_id")
        self._sync_hotkeys()
        self._render_engine_grid()
        self._render_inspector()
        asyncio.run_coroutine_threadsafe(self._broadcast(self._build_state_payload()), self.loop)

    async def _activate_and_broadcast(self, engine_id: str):
        self.config.set_active_engine(engine_id)
        await self.engine_mgr.start_active_engine()
        self._refresh_all_safe()
        await self._broadcast(self._build_state_payload())
        await self.engine_mgr.reanalyze_last()

    async def _apply_and_broadcast(self):
        await self.engine_mgr.apply_options()
        await self._broadcast(self._build_state_payload())
        await self.engine_mgr.reanalyze_last()

    # ---------------------------------------------------------
    # One-Click Desktop Shortcut Creator (No Terminal Needed)
    # ---------------------------------------------------------
    def _create_desktop_shortcut(self):
        if os.name != "nt":
            messagebox.showinfo("Info", "ฟีเจอร์สร้างทางลัดบนหน้าจอรองรับบน Windows")
            return
        try:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            onedrive_desktop = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")
            if os.path.isdir(onedrive_desktop):
                desktop = onedrive_desktop

            lnk_path = os.path.join(desktop, "Chess Engine Studio.lnk")
            if getattr(sys, "frozen", False):
                exe_path = os.path.abspath(sys.executable)
                work_dir = os.path.dirname(exe_path)
                ps_cmd = (
                    f"$s=(New-Object -COM WScript.Shell).CreateShortcut('{lnk_path}');"
                    f"$s.TargetPath='{exe_path}';"
                    f"$s.WorkingDirectory='{work_dir}';"
                    f"$s.IconLocation='{exe_path},0';"
                    f"$s.Save()"
                )
            else:
                script_dir = os.path.dirname(os.path.abspath(__file__))
                vbs_launcher = os.path.join(script_dir, "Start_Chess_Engine_Studio.vbs")
                ps_cmd = (
                    f"$s=(New-Object -COM WScript.Shell).CreateShortcut('{lnk_path}');"
                    f"$s.TargetPath='wscript.exe';"
                    f"$s.Arguments='\"{vbs_launcher}\"';"
                    f"$s.WorkingDirectory='{script_dir}';"
                    f"$s.IconLocation='shell32.dll,22';"
                    f"$s.Save()"
                )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            messagebox.showinfo(
                "สร้างไอคอนสำเร็จ",
                "สร้างทางลัด 'Chess Engine Studio' บนหน้าจอ Desktop เรียบร้อยแล้ว!\n\n"
                "ครั้งต่อไปดับเบิลคลิกที่ไอคอนบนหน้าจอเพื่อเปิดโปรแกรมได้ทันทีโดยไม่ต้องเข้า Terminal",
            )
        except Exception as e:
            messagebox.showerror("สร้างทางลัดไม่สำเร็จ", str(e))

    def _show_help_dialog(self):
        messagebox.showinfo(
            "วิธีใช้งาน Chess Engine Studio",
            "1. กดปุ่ม '+ เพิ่มเอนจิน' ด้านบนซ้ายเพื่อเลือกไฟล์เอนจิน (.exe) เช่น Stockfish, Maia (Lc0), RubiChess หรือ Rodent\n"
            "2. โปรแกรมจะดึงค่าการตั้งค่าทั้งหมดของเอนจินนั้นมาแสดงด้านขวามือทันที (เช่น PersonalityFile, UCI_Elo, Nodes, Threads, Hash)\n"
            "3. ปรับแต่งค่าที่ต้องการแล้วกด 'บันทึกและใช้งานการตั้งค่านี้'\n"
            "4. เปลี่ยนธีมโปรแกรมและส่วนขยายได้จากตัวเลือก 'ธีม' มุมขวาบน (Obsidian Emerald / Midnight Sapphire / Classic Walnut / Pearl Light)\n"
            "5. กดปุ่ม 'ไอคอนหน้าจอ' เพื่อเปิดโปรแกรมได้ในคลิกเดียวโดยไม่ต้องเปิด Terminal",
        )

    def _refresh_all_safe(self):
        if hasattr(self, "root"):
            self.root.after(0, lambda: (self._render_engine_grid(), self._render_inspector()))

    def _refresh_inspector_safe(self):
        if hasattr(self, "root"):
            self.root.after(0, self._render_inspector)

    def _apply_client_count_ui(self, n: int):
        t = self.t
        if not hasattr(self, "status_pill") or not self.status_pill.winfo_exists():
            return
        if n > 0:
            self.status_pill.config(
                text=f"● เชื่อมต่อเบราว์เซอร์แล้ว ({n})",
                bg=t["accent_soft"],
                fg=t["accent_soft_fg"],
                highlightbackground=t["accent"],
            )
        else:
            self.status_pill.config(
                text="● รอการเชื่อมต่อเบราว์เซอร์",
                bg=t["bg_card"],
                fg=t["text_sub"],
                highlightbackground=t["border_subtle"],
            )

    def _update_client_count(self):
        if hasattr(self, "root"):
            self.root.after(0, lambda: self._apply_client_count_ui(len(self.clients)))

    def _update_status_line(self, move: str, score: str, depth: int):
        self.last_analysis_info = (move, score, depth)
        if hasattr(self, "root"):
            self.root.after(
                0,
                lambda: self.live_lbl.winfo_exists()
                and self.live_lbl.config(
                    text=f"ตาเดินแนะนำ: {move}   ·   คะแนน: {score}   ·   Depth {depth}",
                    fg=self.t["accent_soft_fg"],
                ),
            )

    def _toggle_log(self):
        if self.log_visible:
            self.log_frame.pack_forget()
            self.clear_log_btn.pack_forget()
            self.toggle_log_btn.config(text="ดู Log")
            self.log_visible = False
        else:
            self.log_frame.pack(fill="x")
            self.clear_log_btn.pack(side="right", padx=(0, 6))
            self.toggle_log_btn.config(text="ซ่อน Log")
            self.log_visible = True

    def _clear_log(self):
        self.log_buffer.clear()
        if hasattr(self, "log_text") and self.log_text.winfo_exists():
            self.log_text.config(state="normal")
            self.log_text.delete("1.0", tk.END)
            self.log_text.config(state="disabled")

    def log(self, msg: str):
        self.log_buffer.append(msg)
        if len(self.log_buffer) > 300:
            self.log_buffer = self.log_buffer[-300:]

        def _append():
            if hasattr(self, "log_text") and self.log_text.winfo_exists():
                self.log_text.config(state="normal")
                self.log_text.insert(tk.END, msg + "\n")
                self.log_text.see(tk.END)
                self.log_text.config(state="disabled")

        if hasattr(self, "root"):
            self.root.after(0, _append)

    async def _shutdown_all_engines(self):
        await asyncio.gather(
            self.engine_mgr.shutdown(),
            self.eval_snapshot.shutdown(),
            return_exceptions=True,
        )

    def _on_close(self):
        self.hotkey_mgr.stop()
        self.mobile_remote.stop()
        fut = asyncio.run_coroutine_threadsafe(self._shutdown_all_engines(), self.loop)
        try:
            fut.result(timeout=2.5)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = EngineStudioApp()
    app.run()
