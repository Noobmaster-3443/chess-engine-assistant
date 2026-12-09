import asyncio
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, Optional, Set

import websockets

from engine_manager import (
    ConfigStore,
    UCIEngineManager,
    prettify_engine_name,
    probe_uci_engine_sync,
)


# En Croissant-Inspired Sleek Dark Palette
BG_APP = "#141518"
BG_PANEL = "#1a1b1e"
BG_CARD = "#25262b"
BG_CARD_HOVER = "#2c2e33"
BG_INPUT = "#25262b"
BORDER_SUBTLE = "#2c2e33"
BORDER_ACTIVE = "#339af0"
ACCENT_BLUE = "#228be6"
ACCENT_BLUE_HOVER = "#1c7ed6"
ACCENT_GREEN = "#12b886"
TEXT_MAIN = "#f8f9fa"
TEXT_SUB = "#909296"
TEXT_MUTED = "#5c5f66"
DANGER = "#fa5252"


def get_engine_badge_style(name: str):
    low = name.lower()
    if "maia" in low or "lc0" in low or "leela" in low:
        return ("820", "#e64980", "#2b1622")
    if "stockfish" in low:
        return ("♞", "#40c057", "#14291d")
    if "rubi" in low:
        return ("♟", "#fa5252", "#2b1618")
    if "rodent" in low:
        return ("⚙", "#339af0", "#142233")
    if "komodo" in low or "dragon" in low:
        return ("🐉", "#fab005", "#2b2210")
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "AI"
    return (initials[:3], "#38bdf8", "#132533")


class EngineStudioApp:
    def __init__(self):
        self.config = ConfigStore()
        self.clients: Set[websockets.WebSocketServerProtocol] = set()
        self.loop = asyncio.new_event_loop()
        self.engine_mgr = UCIEngineManager(self.config, on_log=self.log)
        self.engine_mgr.on_analysis_callback = self.broadcast_analysis
        self.server = None
        self.log_visible = False

        self.selected_engine_id: Optional[str] = self.config.data.get("active_engine_id")
        if not self.selected_engine_id and self.config.data["engines"]:
            self.selected_engine_id = self.config.data["engines"][0]["id"]

        # Inspector form variable references
        self.inspector_vars: Dict[str, Any] = {}
        self.option_widget_vars: Dict[str, Any] = {}

        self.async_thread = threading.Thread(target=self._run_async_loop, daemon=True)
        self.async_thread.start()

        self._build_gui()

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
                await self._handle_message(websocket, message)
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
            if fen:
                await self.engine_mgr.analyze_fen(fen, depth=depth, multipv=multipv)

        elif msg_type == "stop":
            await self.engine_mgr.stop_search()

        elif msg_type == "select_engine":
            engine_id = data.get("engine_id")
            if engine_id and self.config.set_active_engine(engine_id):
                self.selected_engine_id = engine_id
                await self.engine_mgr.start_active_engine()
                self._refresh_all_safe()
                await self._broadcast(self._build_state_payload())
                await self.engine_mgr.reanalyze_last()

        elif msg_type == "update_settings":
            updates = {}
            for key in ("depth", "movetime", "multipv", "threads", "hash"):
                if key in data:
                    updates[key] = int(data[key])
            if updates:
                self.config.update_settings(**updates)
                await self.engine_mgr.apply_options()
                self._refresh_inspector_safe()
                await self._broadcast(self._build_state_payload())
                await self.engine_mgr.reanalyze_last()

    def _build_state_payload(self):
        return {
            "type": "state",
            "engines": self.config.data["engines"],
            "active_engine_id": self.config.data["active_engine_id"],
            "settings": self.config.data["settings"],
        }

    async def broadcast_analysis(self, payload: dict):
        await self._broadcast(payload)
        lines = payload.get("lines", [])
        top = lines[0] if lines else None
        if top:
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
    # UI Helper Builders (Strictly Integer Fonts)
    # ---------------------------------------------------------
    def _make_btn(
        self,
        parent,
        text,
        command,
        bg=BG_CARD,
        fg=TEXT_MAIN,
        hover_bg=BG_CARD_HOVER,
        padx=10,
        pady=5,
        font=("Segoe UI", 9, "bold"),
    ):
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
            padx=padx,
            pady=pady,
            font=font,
            cursor="hand2",
        )
        if hover_bg:
            btn.bind("<Enter>", lambda _e: btn.config(bg=hover_bg))
            btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
        return btn

    def _section_divider(self, parent, title: str):
        wrap = tk.Frame(parent, bg=BG_PANEL)
        wrap.pack(fill="x", pady=(14, 8))

        left_line = tk.Frame(wrap, bg=BORDER_SUBTLE, height=1)
        left_line.pack(side="left", fill="x", expand=True, padx=(0, 10))

        tk.Label(
            wrap,
            text=title,
            bg=BG_PANEL,
            fg=TEXT_SUB,
            font=("Segoe UI", 9),
        ).pack(side="left")

        right_line = tk.Frame(wrap, bg=BORDER_SUBTLE, height=1)
        right_line.pack(side="left", fill="x", expand=True, padx=(10, 0))

    def _build_gui(self):
        self.root = tk.Tk()
        self.root.title("Chess Engine Studio")
        self.root.geometry("1120x720")
        self.root.minsize(920, 600)
        self.root.configure(bg=BG_APP)

        # Style ttk Combobox for dark mode
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_CARD,
            foreground=TEXT_MAIN,
            arrowcolor=TEXT_SUB,
            bordercolor=BORDER_SUBTLE,
            lightcolor=BORDER_SUBTLE,
            darkcolor=BORDER_SUBTLE,
        )

        # Top Menu Bar (File / View / Help)
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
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

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="แสดง / ซ่อน Log", command=self._toggle_log)
        view_menu.add_command(label="สแกนค่า UCI ของเอนจินใหม่", command=self._reprobe_selected_engine)
        menubar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="วิธีใช้งานด่วน", command=self._show_help_dialog)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

        # Top Title Header Bar
        top_bar = tk.Frame(self.root, bg=BG_APP, padx=20, pady=12)
        top_bar.pack(fill="x")

        title_left = tk.Frame(top_bar, bg=BG_APP)
        title_left.pack(side="left")

        tk.Label(
            title_left,
            text="Engines",
            bg=BG_APP,
            fg=TEXT_MAIN,
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")

        self._make_btn(
            title_left,
            text="📁",
            command=self._scan_folder_dialog,
            bg=BG_APP,
            fg=TEXT_SUB,
            hover_bg=BG_CARD,
            padx=8,
            pady=2,
            font=("Segoe UI", 13),
        ).pack(side="left", padx=(6, 0))

        # Right Header Status + Desktop Shortcut Button
        header_right = tk.Frame(top_bar, bg=BG_APP)
        header_right.pack(side="right")

        self._make_btn(
            header_right,
            text="🖥 สร้างไอคอนหน้าจอ",
            command=self._create_desktop_shortcut,
            bg=BG_CARD,
            fg=TEXT_SUB,
            hover_bg=BG_CARD_HOVER,
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 10))

        self.status_pill = tk.Label(
            header_right,
            text="● รอการเชื่อมต่อเบราว์เซอร์",
            bg=BG_CARD,
            fg=TEXT_SUB,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        self.status_pill.pack(side="left")

        # Main Split Content Area (Left Cards Grid + Right Inspector)
        body = tk.Frame(self.root, bg=BG_APP, padx=20)
        body.pack(fill="both", expand=True)

        # --- LEFT PANE (Engines Grid) ---
        left_pane = tk.Frame(
            body,
            bg=BG_PANEL,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        left_pane.place(relx=0.0, rely=0.0, relwidth=0.47, relheight=1.0)

        # Search + "+" Add Button Row
        search_row = tk.Frame(left_pane, bg=BG_PANEL)
        search_row.pack(fill="x", pady=(0, 12))

        search_box = tk.Frame(
            search_row,
            bg=BG_INPUT,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=8,
            pady=4,
        )
        search_box.pack(side="left", fill="x", expand=True, padx=(0, 8))

        tk.Label(search_box, text="🔍", bg=BG_INPUT, fg=TEXT_MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_engine_grid())
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            relief="flat",
            font=("Segoe UI", 10),
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        self._make_btn(
            search_row,
            text="+",
            command=self._add_engine_dialog,
            bg=BG_CARD,
            fg=TEXT_MAIN,
            hover_bg=ACCENT_BLUE,
            padx=12,
            pady=3,
            font=("Segoe UI", 12, "bold"),
        ).pack(side="right")

        # Scrollable 2-Column Engine Cards Canvas
        grid_wrap = tk.Frame(left_pane, bg=BG_PANEL)
        grid_wrap.pack(fill="both", expand=True)

        self.grid_canvas = tk.Canvas(grid_wrap, bg=BG_PANEL, highlightthickness=0, bd=0)
        grid_scroll = tk.Scrollbar(grid_wrap, orient="vertical", command=self.grid_canvas.yview)
        self.grid_inner = tk.Frame(self.grid_canvas, bg=BG_PANEL)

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
        grid_scroll.pack(side="right", fill="y")

        # --- RIGHT PANE (Engine Settings Inspector) ---
        right_pane = tk.Frame(
            body,
            bg=BG_PANEL,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        right_pane.place(relx=0.485, rely=0.0, relwidth=0.515, relheight=1.0)

        self.insp_canvas = tk.Canvas(right_pane, bg=BG_PANEL, highlightthickness=0, bd=0)
        insp_scroll = tk.Scrollbar(right_pane, orient="vertical", command=self.insp_canvas.yview)
        self.insp_inner = tk.Frame(self.insp_canvas, bg=BG_PANEL, padx=20, pady=16)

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
        insp_scroll.pack(side="right", fill="y")

        # Mouse wheel scrolling support
        self._bind_mousewheel(self.grid_canvas)
        self._bind_mousewheel(self.insp_canvas)

        # Bottom Status Footer
        footer = tk.Frame(self.root, bg=BG_APP, padx=20, pady=8)
        footer.pack(fill="x")

        self.live_lbl = tk.Label(
            footer,
            text="พร้อมวิเคราะห์ · เปิดหน้า Chess.com เพื่อเริ่มใช้งาน",
            bg=BG_APP,
            fg=ACCENT_GREEN,
            font=("Segoe UI", 9, "bold"),
        )
        self.live_lbl.pack(side="left")

        self.toggle_log_btn = self._make_btn(
            footer,
            text="ดู Log",
            command=self._toggle_log,
            bg=BG_APP,
            fg=TEXT_SUB,
            hover_bg=BG_CARD,
            padx=8,
            pady=2,
            font=("Segoe UI", 8),
        )
        self.toggle_log_btn.pack(side="right")

        self.log_frame = tk.Frame(self.root, bg=BG_PANEL, padx=20, pady=4)
        self.log_text = tk.Text(
            self.log_frame,
            height=5,
            bg="#0d0e11",
            fg=TEXT_SUB,
            font=("Consolas", 8),
            state="disabled",
            borderwidth=0,
            padx=8,
            pady=6,
        )
        self.log_text.pack(fill="both", expand=True)

        self._render_engine_grid()
        self._render_inspector()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _bind_mousewheel(self, canvas: tk.Canvas):
        def _on_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

    # ---------------------------------------------------------
    # Left Pane: 2-Column Engine Cards Grid
    # ---------------------------------------------------------
    def _render_engine_grid(self):
        for w in self.grid_inner.winfo_children():
            w.destroy()

        query = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        engines = [
            e for e in self.config.data["engines"]
            if not query or query in e["name"].lower() or query in os.path.basename(e["path"]).lower()
        ]
        active_id = self.config.data.get("active_engine_id")

        if not engines:
            empty = tk.Frame(self.grid_inner, bg=BG_CARD, padx=18, pady=28)
            empty.pack(fill="x", pady=8)
            tk.Label(
                empty,
                text="ยังไม่มีเอนจินในรายการ",
                bg=BG_CARD,
                fg=TEXT_MAIN,
                font=("Segoe UI", 11, "bold"),
            ).pack()
            tk.Label(
                empty,
                text="กดปุ่ม '+' ด้านบนขวาเพื่อเพิ่ม Stockfish, Maia (Lc0), RubiChess หรือ Rodent",
                bg=BG_CARD,
                fg=TEXT_SUB,
                font=("Segoe UI", 9),
                wraplength=340,
            ).pack(pady=(4, 12))
            self._make_btn(
                empty,
                text="+ เพิ่มเอนจิน (.exe)",
                command=self._add_engine_dialog,
                bg=ACCENT_BLUE,
                fg="#ffffff",
                hover_bg=ACCENT_BLUE_HOVER,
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

            border_col = BORDER_ACTIVE if is_selected else BORDER_SUBTLE
            card = tk.Frame(
                self.grid_inner,
                bg=BG_CARD,
                highlightbackground=border_col,
                highlightthickness=2 if is_selected else 1,
                padx=12,
                pady=10,
                cursor="hand2",
            )
            card.grid(row=r, column=c, sticky="nsew", padx=5, pady=5)

            # Top Row: Icon Badge + Name + Exe Filename
            top_row = tk.Frame(card, bg=BG_CARD)
            top_row.pack(fill="x")

            sym, fg_col, bg_col = get_engine_badge_style(eng["name"])
            badge = tk.Label(
                top_row,
                text=sym,
                bg=bg_col,
                fg=fg_col,
                font=("Segoe UI", 12, "bold"),
                width=3,
                height=1,
            )
            badge.pack(side="left", padx=(0, 10), pady=2)

            name_col = tk.Frame(top_row, bg=BG_CARD)
            name_col.pack(side="left", fill="x", expand=True)

            title_line = tk.Frame(name_col, bg=BG_CARD)
            title_line.pack(fill="x")
            lbl_name = tk.Label(
                title_line,
                text=eng["name"],
                bg=BG_CARD,
                fg=TEXT_MAIN,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            )
            lbl_name.pack(side="left")

            if is_active:
                tk.Label(
                    title_line,
                    text="ON",
                    bg="#133829",
                    fg="#38d9a9",
                    font=("Segoe UI", 7, "bold"),
                    padx=5,
                    pady=1,
                ).pack(side="right")

            exe_name = os.path.basename(eng["path"])
            if len(exe_name) > 26:
                exe_name = exe_name[:23] + "..."
            lbl_exe = tk.Label(
                name_col,
                text=exe_name,
                bg=BG_CARD,
                fg=TEXT_SUB,
                font=("Segoe UI", 8),
                anchor="w",
            )
            lbl_exe.pack(fill="x")

            # Bottom Row: ELO on left, VERSION on right
            bot_row = tk.Frame(card, bg=BG_CARD)
            bot_row.pack(fill="x", pady=(12, 0))

            elo_box = tk.Frame(bot_row, bg=BG_CARD)
            elo_box.pack(side="left")
            tk.Label(elo_box, text="ELO", bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(
                elo_box,
                text=str(eng.get("elo", 3000)),
                bg=BG_CARD,
                fg=TEXT_MAIN,
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w")

            ver_box = tk.Frame(bot_row, bg=BG_CARD)
            ver_box.pack(side="right")
            tk.Label(ver_box, text="VERSION", bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 7, "bold")).pack(anchor="e")
            tk.Label(
                ver_box,
                text=str(eng.get("version", "?")),
                bg=BG_CARD,
                fg=TEXT_MAIN,
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="e")

            # Make whole card clickable
            self._bind_card_click(card, eng["id"])

    def _bind_card_click(self, widget, engine_id: str):
        widget.bind("<Button-1>", lambda _e, eid=engine_id: self._select_and_activate_engine(eid))
        for child in widget.winfo_children():
            self._bind_card_click(child, engine_id)

    def _select_and_activate_engine(self, engine_id: str):
        self.selected_engine_id = engine_id
        self.config.set_active_engine(engine_id)
        self._render_engine_grid()
        self._render_inspector()
        asyncio.run_coroutine_threadsafe(self._activate_and_broadcast(engine_id), self.loop)

    # ---------------------------------------------------------
    # Right Pane: Full En Croissant-Style Settings Inspector
    # ---------------------------------------------------------
    def _render_inspector(self):
        for w in self.insp_inner.winfo_children():
            w.destroy()
        self.inspector_vars.clear()
        self.option_widget_vars.clear()

        eng = self.config.get_engine(self.selected_engine_id)
        if not eng:
            tk.Label(
                self.insp_inner,
                text="เลือกเอนจินทางด้านซ้ายเพื่อปรับแต่งค่า (Personality, ELO, Threads, Hash)",
                bg=BG_PANEL,
                fg=TEXT_SUB,
                font=("Segoe UI", 10),
                wraplength=420,
            ).pack(pady=60)
            return

        is_active = eng["id"] == self.config.data.get("active_engine_id")

        # Top Action Bar for Selected Engine
        action_bar = tk.Frame(self.insp_inner, bg=BG_PANEL)
        action_bar.pack(fill="x", pady=(0, 4))

        if is_active:
            tk.Label(
                action_bar,
                text="● กำลังใช้งานกับ Chess.com",
                bg="#133829",
                fg="#38d9a9",
                font=("Segoe UI", 9, "bold"),
                padx=10,
                pady=4,
            ).pack(side="left")
        else:
            self._make_btn(
                action_bar,
                text="⚡ ใช้เอนจินนี้",
                command=lambda eid=eng["id"]: self._select_and_activate_engine(eid),
                bg=ACCENT_BLUE,
                fg="#ffffff",
                hover_bg=ACCENT_BLUE_HOVER,
                padx=12,
                pady=4,
            ).pack(side="left")

        self._make_btn(
            action_bar,
            text="ลบเอนจิน",
            command=lambda e=eng: self._remove_engine(e),
            bg=BG_CARD,
            fg=DANGER,
            hover_bg="#2b1618",
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right")

        self._make_btn(
            action_bar,
            text="↺ คืนค่าเริ่มต้น",
            command=self._reset_selected_defaults,
            bg=BG_CARD,
            fg=TEXT_SUB,
            hover_bg=BG_CARD_HOVER,
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right", padx=(0, 6))

        # --- SECTION 1: General settings ---
        self._section_divider(self.insp_inner, "General settings")

        gen_row1 = tk.Frame(self.insp_inner, bg=BG_PANEL)
        gen_row1.pack(fill="x", pady=(0, 10))

        name_box = tk.Frame(gen_row1, bg=BG_PANEL)
        name_box.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(name_box, text="Name", bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 3))
        name_var = tk.StringVar(value=eng["name"])
        self.inspector_vars["name"] = name_var
        tk.Entry(
            name_box,
            textvariable=name_var,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            relief="flat",
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            font=("Segoe UI", 10),
        ).pack(fill="x", ipady=5, ipadx=6)

        ver_box = tk.Frame(gen_row1, bg=BG_PANEL)
        ver_box.pack(side="right")
        tk.Label(ver_box, text="Version", bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 3))
        ver_var = tk.StringVar(value=str(eng.get("version", "?")))
        self.inspector_vars["version"] = ver_var
        tk.Entry(
            ver_box,
            textvariable=ver_var,
            width=10,
            bg=BG_INPUT,
            fg=TEXT_SUB,
            insertbackground=TEXT_MAIN,
            relief="flat",
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            font=("Segoe UI", 10),
        ).pack(ipady=5, ipadx=6)

        elo_row = tk.Frame(self.insp_inner, bg=BG_PANEL)
        elo_row.pack(fill="x", pady=(0, 4))
        tk.Label(elo_row, text="ELO", bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 3))
        elo_var = tk.IntVar(value=int(eng.get("elo", 3000)))
        self.inspector_vars["elo"] = elo_var
        tk.Spinbox(
            elo_row,
            from_=100,
            to=4500,
            textvariable=elo_var,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            buttonbackground=BG_CARD_HOVER,
            relief="flat",
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            font=("Segoe UI", 10),
        ).pack(fill="x", ipady=4, ipadx=6)

        # --- SECTION 2: Search settings ---
        self._section_divider(self.insp_inner, "Search settings")

        search_cfg_row = tk.Frame(self.insp_inner, bg=BG_PANEL)
        search_cfg_row.pack(fill="x", pady=(0, 4))
        search_cfg_row.columnconfigure(0, weight=1, uniform="srow")
        search_cfg_row.columnconfigure(1, weight=1, uniform="srow")

        mode_var = tk.StringVar(value=eng.get("search_mode", "Depth"))
        self.inspector_vars["search_mode"] = mode_var
        mode_combo = ttk.Combobox(
            search_cfg_row,
            textvariable=mode_var,
            values=["Depth", "Time", "Nodes"],
            state="readonly",
            style="Dark.TCombobox",
            font=("Segoe UI", 10),
        )
        mode_combo.grid(row=0, column=0, sticky="ew", padx=(0, 8), ipady=3)

        sval_var = tk.IntVar(value=int(eng.get("search_value", 16)))
        self.inspector_vars["search_value"] = sval_var
        tk.Spinbox(
            search_cfg_row,
            from_=1,
            to=10000000,
            textvariable=sval_var,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            buttonbackground=BG_CARD_HOVER,
            relief="flat",
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            font=("Segoe UI", 10),
        ).grid(row=0, column=1, sticky="ew", padx=(8, 0), ipady=4, ipadx=6)

        # --- SECTION 3: Advanced settings (Dynamic UCI Options) ---
        self._section_divider(self.insp_inner, "Advanced settings")

        uci_opts = eng.get("uci_options", [])
        opt_vals = eng.get("option_values", {})

        if not uci_opts:
            # Fallback basic options if engine hasn't been probed yet
            uci_opts = [
                {"name": "Hash", "type": "spin", "default": 128, "min": 1, "max": 4096},
                {"name": "Threads", "type": "spin", "default": 2, "min": 1, "max": 32},
                {"name": "MultiPV", "type": "spin", "default": 2, "min": 1, "max": 5},
            ]

        spin_opts = [o for o in uci_opts if o["type"] == "spin"]
        combo_opts = [o for o in uci_opts if o["type"] == "combo"]
        string_opts = [o for o in uci_opts if o["type"] == "string"]
        check_opts = [o for o in uci_opts if o["type"] == "check"]
        button_opts = [o for o in uci_opts if o["type"] == "button"]

        # 3A. 2-Column Spinbox Grid (Hash, Threads, MultiPV, UCI_Elo, nnueEvalPercentage, etc.)
        if spin_opts:
            spin_grid = tk.Frame(self.insp_inner, bg=BG_PANEL)
            spin_grid.pack(fill="x", pady=(0, 6))
            spin_grid.columnconfigure(0, weight=1, uniform="sp")
            spin_grid.columnconfigure(1, weight=1, uniform="sp")

            for idx, opt in enumerate(spin_opts):
                r = idx // 2
                c = idx % 2
                cell = tk.Frame(spin_grid, bg=BG_PANEL)
                cell.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 8, 8 if c == 0 else 0), pady=4)

                tk.Label(cell, text=opt["name"], bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(
                    anchor="w", pady=(0, 2)
                )
                cur = opt_vals.get(opt["name"], opt.get("default", 0))
                var = tk.IntVar(value=int(cur))
                self.option_widget_vars[opt["name"]] = ("spin", var)

                tk.Spinbox(
                    cell,
                    from_=int(opt.get("min", -100000)),
                    to=int(opt.get("max", 100000)),
                    textvariable=var,
                    bg=BG_INPUT,
                    fg=TEXT_MAIN,
                    buttonbackground=BG_CARD_HOVER,
                    relief="flat",
                    highlightbackground=BORDER_SUBTLE,
                    highlightthickness=1,
                    font=("Segoe UI", 10),
                ).pack(fill="x", ipady=4, ipadx=6)

        # 3B. Combo Dropdown Options
        if combo_opts:
            combo_grid = tk.Frame(self.insp_inner, bg=BG_PANEL)
            combo_grid.pack(fill="x", pady=(0, 6))
            combo_grid.columnconfigure(0, weight=1, uniform="cb")
            combo_grid.columnconfigure(1, weight=1, uniform="cb")

            for idx, opt in enumerate(combo_opts):
                r = idx // 2
                c = idx % 2
                cell = tk.Frame(combo_grid, bg=BG_PANEL)
                cell.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 8, 8 if c == 0 else 0), pady=4)

                tk.Label(cell, text=opt["name"], bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(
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
                    style="Dark.TCombobox",
                    font=("Segoe UI", 9),
                ).pack(fill="x", ipady=3)

        # 3C. String / File Options (PersonalityFile, WeightsFile, EvalFile, NNUE, BookFile, etc.)
        for opt in string_opts:
            row = tk.Frame(self.insp_inner, bg=BG_PANEL)
            row.pack(fill="x", pady=5)

            tk.Label(row, text=opt["name"], bg=BG_PANEL, fg=TEXT_MAIN, font=("Segoe UI", 9, "bold")).pack(
                anchor="w", pady=(0, 2)
            )
            input_line = tk.Frame(row, bg=BG_PANEL)
            input_line.pack(fill="x")

            cur = str(opt_vals.get(opt["name"], opt.get("default", "")))
            var = tk.StringVar(value=cur)
            self.option_widget_vars[opt["name"]] = ("string", var)

            tk.Entry(
                input_line,
                textvariable=var,
                bg=BG_INPUT,
                fg=TEXT_MAIN,
                insertbackground=TEXT_MAIN,
                relief="flat",
                highlightbackground=BORDER_SUBTLE,
                highlightthickness=1,
                font=("Segoe UI", 9),
            ).pack(side="left", fill="x", expand=True, ipady=5, ipadx=6)

            # Show Browse & Clear buttons for file/path options (PersonalityFile, WeightsFile, etc.)
            low_opt = opt["name"].lower()
            is_path_opt = any(k in low_opt for k in ("file", "path", "weights", "book", "syzygy", "nnue", "eval"))
            if is_path_opt:
                self._make_btn(
                    input_line,
                    text="...",
                    command=lambda v=var, oname=opt["name"]: self._browse_option_file(v, oname),
                    bg=BG_CARD_HOVER,
                    fg=TEXT_MAIN,
                    hover_bg=ACCENT_BLUE,
                    padx=9,
                    pady=4,
                    font=("Segoe UI", 9, "bold"),
                ).pack(side="left", padx=(4, 0))

            self._make_btn(
                input_line,
                text="×",
                command=lambda v=var: v.set(""),
                bg=BG_CARD_HOVER,
                fg=TEXT_SUB,
                hover_bg="#2b1618",
                padx=8,
                pady=4,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", padx=(4, 0))

        # 3D. 2-Column Checkboxes (PrintPv, UCI_LimitStrength, Taunting, Ponder, UseBook, etc.)
        if check_opts:
            chk_grid = tk.Frame(self.insp_inner, bg=BG_PANEL)
            chk_grid.pack(fill="x", pady=(10, 6))
            chk_grid.columnconfigure(0, weight=1, uniform="ck")
            chk_grid.columnconfigure(1, weight=1, uniform="ck")

            for idx, opt in enumerate(check_opts):
                r = idx // 2
                c = idx % 2
                cur = bool(opt_vals.get(opt["name"], opt.get("default", False)))
                var = tk.BooleanVar(value=cur)
                self.option_widget_vars[opt["name"]] = ("check", var)

                cb = tk.Checkbutton(
                    chk_grid,
                    text=opt["name"],
                    variable=var,
                    bg=BG_PANEL,
                    fg=TEXT_MAIN,
                    selectcolor=ACCENT_BLUE,
                    activebackground=BG_PANEL,
                    activeforeground=TEXT_MAIN,
                    font=("Segoe UI", 9),
                    anchor="w",
                    cursor="hand2",
                )
                cb.grid(row=r, column=c, sticky="w", pady=3, padx=(0 if c == 0 else 8, 0))

        # 3E. UCI Action Buttons (e.g. Clear Hash)
        if button_opts:
            btn_row = tk.Frame(self.insp_inner, bg=BG_PANEL)
            btn_row.pack(fill="x", pady=(6, 6))
            for opt in button_opts:
                self._make_btn(
                    btn_row,
                    text=opt["name"],
                    command=lambda bname=opt["name"]: asyncio.run_coroutine_threadsafe(
                        self.engine_mgr.trigger_uci_button(bname), self.loop
                    ),
                    bg=BG_CARD,
                    fg=TEXT_SUB,
                    hover_bg=BG_CARD_HOVER,
                    padx=10,
                    pady=4,
                    font=("Segoe UI", 8, "bold"),
                ).pack(side="left", padx=(0, 6))

        # Bottom Save & Apply Button
        save_bar = tk.Frame(self.insp_inner, bg=BG_PANEL)
        save_bar.pack(fill="x", pady=(16, 8))

        self._make_btn(
            save_bar,
            text="✓ บันทึกและใช้งานการตั้งค่านี้ (Save & Apply)",
            command=self._save_inspector_settings,
            bg=ACCENT_BLUE,
            fg="#ffffff",
            hover_bg=ACCENT_BLUE_HOVER,
            padx=16,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        ).pack(fill="x")

    def _browse_option_file(self, target_var: tk.StringVar, opt_name: str):
        eng = self.config.get_engine(self.selected_engine_id)
        init_dir = os.path.dirname(eng["path"]) if eng else os.getcwd()
        chosen = filedialog.askopenfilename(
            title=f"เลือกไฟล์สำหรับ {opt_name}",
            initialdir=init_dir,
            filetypes=[("All Files", "*.*"), ("Text / Personality (*.txt)", "*.txt"), ("Weights / NNUE", "*.pb;*.pb.gz;*.nnue")],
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

            # Sync global settings if this is the active engine
            if eng["id"] == self.config.data.get("active_engine_id"):
                if "MultiPV" in ov:
                    self.config.data["settings"]["multipv"] = int(ov["MultiPV"])
                if eng["search_mode"] == "Depth":
                    self.config.data["settings"]["depth"] = int(eng["search_value"])

            self.config.save()
            self._render_engine_grid()
            self.log(f"Saved settings for {eng['name']}")
            asyncio.run_coroutine_threadsafe(self._apply_and_broadcast(), self.loop)
        except Exception as e:
            messagebox.showerror("ค่าไม่ถูกต้อง", f"กรุณาตรวจสอบตัวเลขที่กรอก:\n{e}")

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
            messagebox.showinfo("สำเร็จ", f"อัปเดตตัวเลือก UCI ของ {eng['name']} เรียบร้อยแล้ว ({len(info['uci_options'])} ตัวเลือก)")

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
            script_dir = os.path.dirname(os.path.abspath(__file__))
            vbs_launcher = os.path.join(script_dir, "Start_Chess_Engine_Studio.vbs")
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            onedrive_desktop = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")
            if os.path.isdir(onedrive_desktop):
                desktop = onedrive_desktop

            lnk_path = os.path.join(desktop, "Chess Engine Studio.lnk")
            ps_cmd = (
                f"$s=(New-Object -COM WScript.Shell).CreateShortcut('{lnk_path}');"
                f"$s.TargetPath='wscript.exe';"
                f"$s.Arguments='\"{vbs_launcher}\"';"
                f"$s.WorkingDirectory='{script_dir}';"
                f"$s.IconLocation='shell32.dll,22';"
                f"$s.Save()"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            messagebox.showinfo(
                "สร้างไอคอนสำเร็จ",
                f"สร้างทางลัด 'Chess Engine Studio' บนหน้าจอ Desktop เรียบร้อยแล้ว!\n\nครั้งต่อไปดับเบิลคลิกที่ไอคอนบนหน้าจอเพื่อเปิดโปรแกรมได้ทันทีโดยไม่ต้องเข้า Terminal",
            )
        except Exception as e:
            messagebox.showerror("สร้างทางลัดไม่สำเร็จ", str(e))

    def _show_help_dialog(self):
        messagebox.showinfo(
            "วิธีใช้งาน Chess Engine Studio",
            "1. กดปุ่ม '+' ด้านบนซ้ายเพื่อเลือกไฟล์เอนจิน (.exe) เช่น Stockfish, Maia (Lc0), RubiChess หรือ Rodent\n"
            "2. โปรแกรมจะดึงค่าการตั้งค่าทั้งหมดของเอนจินนั้นมาแสดงด้านขวามือทันที (เช่น PersonalityFile, UCI_Elo, Nodes, Threads, Hash)\n"
            "3. ปรับแต่งค่าที่ต้องการแล้วกด 'บันทึกและใช้งานการตั้งค่านี้'\n"
            "4. กดปุ่ม 'สร้างไอคอนหน้าจอ' ด้านบนขวา เพื่อเปิดโปรแกรมได้ในคลิกเดียวโดยไม่ต้องเปิด Terminal",
        )

    def _refresh_all_safe(self):
        if hasattr(self, "root"):
            self.root.after(0, lambda: (self._render_engine_grid(), self._render_inspector()))

    def _refresh_inspector_safe(self):
        if hasattr(self, "root"):
            self.root.after(0, self._render_inspector)

    def _update_client_count(self):
        def _upd():
            n = len(self.clients)
            if n > 0:
                self.status_pill.config(
                    text=f"● เชื่อมต่อเบราว์เซอร์แล้ว ({n})",
                    bg="#133829",
                    fg="#38d9a9",
                )
            else:
                self.status_pill.config(
                    text="● รอการเชื่อมต่อเบราว์เซอร์",
                    bg=BG_CARD,
                    fg=TEXT_SUB,
                )
        if hasattr(self, "root"):
            self.root.after(0, _upd)

    def _update_status_line(self, move: str, score: str, depth: int):
        if hasattr(self, "root"):
            self.root.after(
                0,
                lambda: self.live_lbl.config(
                    text=f"ตาเดินแนะนำ: {move}   |   คะแนน: {score}   |   Depth {depth}"
                ),
            )

    def _toggle_log(self):
        if self.log_visible:
            self.log_frame.pack_forget()
            self.toggle_log_btn.config(text="ดู Log")
            self.log_visible = False
        else:
            self.log_frame.pack(fill="x", pady=(0, 8))
            self.toggle_log_btn.config(text="ซ่อน Log")
            self.log_visible = True

    def log(self, msg: str):
        def _append():
            self.log_text.config(state="normal")
            self.log_text.insert(tk.END, msg + "\n")
            self.log_text.see(tk.END)
            self.log_text.config(state="disabled")
        if hasattr(self, "root"):
            self.root.after(0, _append)

    def _on_close(self):
        fut = asyncio.run_coroutine_threadsafe(self.engine_mgr.shutdown(), self.loop)
        try:
            fut.result(timeout=2.0)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = EngineStudioApp()
    app.run()
