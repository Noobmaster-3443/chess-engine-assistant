"""Dependency-free Windows global hotkey manager using RegisterHotKey via ctypes."""

import os
import threading
from typing import Callable, Dict, List, Optional, Tuple


MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

_SPECIAL_VK = {
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "HOME": 0x24,
    "END": 0x23,
    "PGUP": 0x21,
    "PGDN": 0x22,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "MINUS": 0xBD,
    "EQUAL": 0xBB,
    "BRACKETLEFT": 0xDB,
    "BRACKETRIGHT": 0xDD,
    "SEMICOLON": 0xBA,
    "QUOTE": 0xDE,
    "COMMA": 0xBC,
    "PERIOD": 0xBE,
    "SLASH": 0xBF,
    "BACKQUOTE": 0xC0,
    "`": 0xC0,
    "-": 0xBD,
    "=": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
}


def parse_hotkey_combo(combo: str) -> Optional[Tuple[int, int, bool]]:
    """
    Parse a human-readable key combo such as 'Alt+1', 'Ctrl+Shift+S', or 'F8'
    into (modifiers, vk_code, is_safe_global).

    is_safe_global is True when the combo uses Ctrl/Alt/Win or an F-key, so we
    never hijack normal typing in other applications.
    """
    if not combo or not isinstance(combo, str):
        return None
    parts = [p.strip() for p in combo.split("+") if p.strip()]
    if not parts:
        return None

    mods = 0
    has_non_shift_mod = False
    key_part = parts[-1].upper()

    for token in parts[:-1]:
        low = token.lower()
        if low in ("ctrl", "control"):
            mods |= MOD_CONTROL
            has_non_shift_mod = True
        elif low == "alt":
            mods |= MOD_ALT
            has_non_shift_mod = True
        elif low == "shift":
            mods |= MOD_SHIFT
        elif low in ("win", "meta", "super"):
            mods |= MOD_WIN
            has_non_shift_mod = True
        else:
            return None

    vk = _SPECIAL_VK.get(key_part)
    is_fkey = key_part in {f"F{i}" for i in range(1, 13)}
    if vk is None:
        if len(key_part) == 1 and ("A" <= key_part <= "Z" or "0" <= key_part <= "9"):
            vk = ord(key_part)
        else:
            return None

    is_safe_global = has_non_shift_mod or is_fkey
    return (mods, vk, is_safe_global)


class GlobalHotkeyManager:
    """Registers OS-level hotkeys on Windows without external dependencies."""

    def __init__(self, on_trigger: Callable[[int], None], on_log: Optional[Callable[[str], None]] = None):
        self.on_trigger = on_trigger
        self.on_log = on_log or (lambda _msg: None)
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self.registered_slots: List[int] = []
        self.failed_combos: List[str] = []

    def stop(self):
        with self._lock:
            tid = self._thread_id
            thread = self._thread
            self._thread = None
            self._thread_id = None
            self.registered_slots = []
        if os.name == "nt" and tid:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.5)

    def register_slots(self, keybinds: List[Dict], enabled: bool = True):
        """Replace currently registered global hotkeys with the supplied slot list."""
        self.stop()
        if os.name != "nt" or not enabled:
            return

        active_bindings = []
        for kb in keybinds:
            eng_id = str(kb.get("engine_id", "")).strip()
            key_str = str(kb.get("key", "")).strip()
            slot = int(kb.get("slot", 0))
            if not eng_id or not key_str or slot <= 0:
                continue
            parsed = parse_hotkey_combo(key_str)
            if not parsed:
                continue
            mods, vk, is_safe = parsed
            if not is_safe:
                continue
            active_bindings.append((slot, key_str, mods, vk))

        if not active_bindings:
            return

        self._ready.clear()
        self.failed_combos = []
        t = threading.Thread(target=self._run_loop, args=(active_bindings,), daemon=True)
        with self._lock:
            self._thread = t
        t.start()
        self._ready.wait(timeout=1.5)

    def _run_loop(self, bindings: List[Tuple[int, str, int, int]]):
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        tid = kernel32.GetCurrentThreadId()
        with self._lock:
            self._thread_id = tid

        registered: Dict[int, int] = {}
        failed: List[str] = []
        for slot, key_str, mods, vk in bindings:
            hk_id = 1000 + slot
            if user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk):
                registered[hk_id] = slot
            else:
                failed.append(f"Slot {slot} ({key_str})")

        self.registered_slots = list(registered.values())
        self.failed_combos = failed
        self._ready.set()

        if failed:
            self.on_log(f"Global hotkey conflict/unavailable: {', '.join(failed)}")
        if registered:
            self.on_log(f"Registered {len(registered)} global hotkey(s) for engine slots.")

        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    slot = registered.get(int(msg.wParam))
                    if slot is not None:
                        try:
                            self.on_trigger(slot)
                        except Exception as e:
                            self.on_log(f"Hotkey handler error: {e}")
        finally:
            for hk_id in registered:
                try:
                    user32.UnregisterHotKey(None, hk_id)
                except Exception:
                    pass
