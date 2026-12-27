import asyncio
from collections import OrderedDict
import json
import os
import re
import subprocess
import sys
import time
import uuid
from typing import Callable, Optional, Dict, Any, List, Tuple

from session_scheduler import (
    apply_config_update as scheduler_apply_config_update,
    build_public_status as scheduler_public_status,
    default_session_scheduler,
    is_session_complete as scheduler_is_complete,
    normalize_session_scheduler,
    record_game_result as scheduler_record_game_result,
    reset_session as scheduler_reset_session,
    select_engine_id as scheduler_select_engine_id,
    shuffle_remaining as scheduler_shuffle_remaining,
    start_game as scheduler_start_game,
)


def resolve_config_path() -> str:
    """Resolve config.json safely for both source execution and PyInstaller .exe builds."""
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        nested = os.path.join(exe_dir, "local_engine_server", "config.json")
        if os.path.isfile(nested):
            return nested
        local_cfg = os.path.join(exe_dir, "config.json")
        return local_cfg
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


CONFIG_PATH = resolve_config_path()

DEFAULT_KEYBIND_SLOTS = 6


def default_keybinds() -> List[Dict[str, Any]]:
    return [
        {"slot": i, "key": f"Alt+{i}", "engine_id": ""}
        for i in range(1, DEFAULT_KEYBIND_SLOTS + 1)
    ]


def prettify_engine_name(filename: str) -> str:
    base = os.path.splitext(os.path.basename(filename))[0]
    low = base.lower()
    if "maia" in low:
        m = re.search(r"maia[-_]?(\d+)", low)
        return f"Maia-{m.group(1)}" if m else "Maia"
    if "stockfish" in low:
        return "Stockfish"
    if "lc0" in low or "leela" in low:
        return "Leela Chess Zero (Lc0)"
    if "rodent" in low:
        return "Rodent NNUE" if "nnue" in low else "Rodent IV"
    if "rubi" in low:
        return "RubiChess"
    if "dragon" in low:
        return "Komodo Dragon"
    if "komodo" in low:
        return "Komodo"
    if "ethereal" in low:
        return "Ethereal"
    if "berserk" in low:
        return "Berserk"
    if "koivisto" in low:
        return "Koivisto"
    cleaned = re.sub(
        r"[-_](windows|win64|win32|x86|64|avx2|bmi2|sse41|popcnt|modern|nnue|universal).*",
        "",
        base,
        flags=re.I,
    )
    cleaned = cleaned.replace("-", " ").replace("_", " ").strip()
    return cleaned.title() if cleaned else base


def guess_default_elo(name: str, id_name: str = "") -> int:
    combined = f"{name} {id_name}".lower()
    m = re.search(r"maia[-_ ]?(\d{3,4})", combined)
    if m:
        return int(m.group(1))
    if "stockfish" in combined:
        return 3635
    if "rubi" in combined:
        return 3600
    if "dragon" in combined or "komodo" in combined:
        return 3550
    if "berserk" in combined or "ethereal" in combined or "koivisto" in combined:
        return 3500
    if "lc0" in combined or "leela" in combined:
        return 3450
    if "rodent" in combined:
        return 2800
    return 3000


def extract_version_from_id(id_name: str, filename: str = "") -> str:
    if id_name:
        # e.g. "Stockfish 17" -> "17", "Lc0 v0.31.1" -> "0.31.1", "RubiChess 20240817" -> "20240817"
        m = re.search(r"\bv?(\d+(?:\.\d+)+|\d{6,8}|\b1[4-9]\b|\b2\d\b)", id_name)
        if m:
            return m.group(1)
    if filename:
        m2 = re.search(r"(\d{6,8}|v?\d+\.\d+(?:\.\d+)?)", os.path.basename(filename))
        if m2:
            return m2.group(1).lstrip("v")
    return "?"


def parse_uci_option_line(line: str) -> Optional[Dict[str, Any]]:
    """
    Parse UCI option declarations:
      option name Hash type spin default 16 min 1 max 33554432
      option name UCI_LimitStrength type check default false
      option name PersonalityFile type string default default.txt
      option name Clear Hash type button
      option name Style type combo default Normal var Solid var Normal var Active
    """
    if not line.startswith("option name "):
        return None
    m_type = re.search(r"\s+type\s+(spin|check|string|combo|button)\b", line)
    if not m_type:
        return None

    name = line[len("option name "):m_type.start()].strip()
    opt_type = m_type.group(1)
    rest = line[m_type.end():].strip()

    spec: Dict[str, Any] = {
        "name": name,
        "type": opt_type,
    }

    if opt_type == "spin":
        m_def = re.search(r"\bdefault\s+(-?\d+)", rest)
        m_min = re.search(r"\bmin\s+(-?\d+)", rest)
        m_max = re.search(r"\bmax\s+(-?\d+)", rest)
        spec["default"] = int(m_def.group(1)) if m_def else 0
        spec["min"] = int(m_min.group(1)) if m_min else -100000
        spec["max"] = int(m_max.group(1)) if m_max else 100000

    elif opt_type == "check":
        m_def = re.search(r"\bdefault\s+(true|false)", rest, flags=re.I)
        spec["default"] = (m_def.group(1).lower() == "true") if m_def else False

    elif opt_type == "string":
        m_def = re.search(r"\bdefault\s*(.*)$", rest)
        val = m_def.group(1).strip() if m_def else ""
        if val == "<empty>":
            val = ""
        spec["default"] = val

    elif opt_type == "combo":
        # Split on ' var '
        parts = rest.split(" var ")
        first = parts[0].strip()
        m_def = re.search(r"\bdefault\s+(.+)$", first)
        spec["default"] = m_def.group(1).strip() if m_def else ""
        spec["vars"] = [p.strip() for p in parts[1:] if p.strip()]
        if spec["default"] and spec["default"] not in spec["vars"]:
            spec["vars"].insert(0, spec["default"])

    return spec


def probe_uci_engine_sync(path: str, timeout: float = 6.0) -> Dict[str, Any]:
    """Synchronously launch a UCI engine, send 'uci', collect id + option specs, and quit."""
    result: Dict[str, Any] = {
        "ok": False,
        "id_name": "",
        "id_author": "",
        "version": extract_version_from_id("", path),
        "uci_options": [],
        "error": "",
    }
    if not os.path.isfile(path):
        result["error"] = "File not found"
        return result

    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = None
    try:
        proc = subprocess.Popen(
            [path],
            cwd=os.path.dirname(path),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(b"uci\n")
        proc.stdin.flush()

        import time
        deadline = time.time() + timeout
        options: List[Dict[str, Any]] = []
        while time.time() < deadline:
            raw = proc.stdout.readline()
            if not raw:
                break
            line = raw.decode("utf-8", errors="ignore").strip()
            if line.startswith("id name "):
                result["id_name"] = line[len("id name "):].strip()
            elif line.startswith("id author "):
                result["id_author"] = line[len("id author "):].strip()
            elif line.startswith("option name "):
                parsed = parse_uci_option_line(line)
                if parsed:
                    options.append(parsed)
            elif line == "uciok":
                result["ok"] = True
                break

        result["uci_options"] = options
        if result["id_name"]:
            result["version"] = extract_version_from_id(result["id_name"], path)

        try:
            proc.stdin.write(b"quit\n")
            proc.stdin.flush()
            proc.wait(timeout=1.5)
        except Exception:
            proc.kill()
    except Exception as e:
        result["error"] = str(e)
        if proc:
            try:
                proc.kill()
            except Exception:
                pass

    return result


class ConfigStore:
    def __init__(self, path: str = CONFIG_PATH):
        self.path = path
        self.data = self._load()

    def _load(self) -> Dict[str, Any]:
        default: Dict[str, Any] = {
            "engines": [],
            "active_engine_id": None,
            "settings": {
                "depth": 16,
                "movetime": 2,
                "multipv": 2,
                "threads": 2,
                "hash": 128,
                "port": 8765,
                "theme": "obsidian",
                "global_hotkeys": True,
            },
            "keybinds": default_keybinds(),
            "session_scheduler": default_session_scheduler(),
        }
        if not os.path.exists(self.path):
            self._save(default)
            return default
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            engines = loaded.get("engines", [])
            for eng in engines:
                self._normalize_engine_record(eng)
            default["engines"] = engines
            default["active_engine_id"] = loaded.get("active_engine_id")
            default["settings"].update(loaded.get("settings", {}))
            default["keybinds"] = self._normalize_keybinds(loaded.get("keybinds"))
            valid_ids = {str(e.get("id", "")) for e in engines if e.get("id")}
            default["session_scheduler"] = normalize_session_scheduler(
                loaded.get("session_scheduler"),
                valid_engine_ids=valid_ids,
            )
            return default
        except Exception:
            return default

    def _normalize_keybinds(self, raw: Any) -> List[Dict[str, Any]]:
        if not isinstance(raw, list) or not raw:
            return default_keybinds()
        normalized: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw[:DEFAULT_KEYBIND_SLOTS], start=1):
            if not isinstance(item, dict):
                continue
            normalized.append({
                "slot": int(item.get("slot", idx)),
                "key": str(item.get("key", "")).strip(),
                "engine_id": str(item.get("engine_id", "")).strip(),
            })
        while len(normalized) < DEFAULT_KEYBIND_SLOTS:
            n = len(normalized) + 1
            normalized.append({"slot": n, "key": f"Alt+{n}", "engine_id": ""})
        return normalized

    def get_keybinds(self) -> List[Dict[str, Any]]:
        return self.data.setdefault("keybinds", default_keybinds())

    def set_keybinds(self, keybinds: List[Dict[str, Any]]):
        self.data["keybinds"] = self._normalize_keybinds(keybinds)
        self.save()

    def get_session_scheduler(self) -> Dict[str, Any]:
        valid_ids = {str(e.get("id", "")) for e in self.data.get("engines", []) if e.get("id")}
        raw = self.data.get("session_scheduler")
        if not isinstance(raw, dict):
            sched = default_session_scheduler()
            self.data["session_scheduler"] = sched
            return sched
        if "queue" not in raw or "current_target" not in raw:
            sched = normalize_session_scheduler(raw, valid_engine_ids=valid_ids)
            self.data["session_scheduler"] = sched
            return sched
        return raw

    def get_session_scheduler_status(self) -> Dict[str, Any]:
        return scheduler_public_status(self.get_session_scheduler())

    def update_session_scheduler(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        valid_ids = {str(e.get("id", "")) for e in self.data.get("engines", []) if e.get("id")}
        sched = self.get_session_scheduler()
        scheduler_apply_config_update(sched, updates, valid_engine_ids=valid_ids)
        self.save()
        return scheduler_public_status(sched)

    def reset_session_scheduler(self) -> Dict[str, Any]:
        sched = self.get_session_scheduler()
        scheduler_reset_session(sched)
        self.save()
        return scheduler_public_status(sched)

    def shuffle_session_scheduler(self) -> Dict[str, Any]:
        sched = self.get_session_scheduler()
        scheduler_shuffle_remaining(sched)
        self.save()
        return scheduler_public_status(sched)

    def start_session_game(self, game_id: str = "") -> str:
        sched = self.get_session_scheduler()
        target = scheduler_start_game(sched, game_id=game_id)
        self.save()
        return target

    def record_session_game_result(self, result: str, game_id: str = "") -> Tuple[bool, str]:
        sched = self.get_session_scheduler()
        ok, status = scheduler_record_game_result(sched, result=result, game_id=game_id)
        if ok:
            self.save()
        return ok, status

    def get_scheduled_engine_id(self) -> Optional[str]:
        sched = self.get_session_scheduler()
        if not sched.get("enabled") or scheduler_is_complete(sched):
            return None
        eng_id = scheduler_select_engine_id(sched)
        if eng_id and self.get_engine(eng_id):
            return eng_id
        return None

    def _normalize_engine_record(self, eng: Dict[str, Any]):
        eng.setdefault("version", extract_version_from_id("", eng.get("path", "")))
        eng.setdefault("elo", guess_default_elo(eng.get("name", "")))
        eng.setdefault("search_mode", "Depth")  # "Depth" | "Time" | "Nodes"
        eng.setdefault("search_value", int(self.data["settings"].get("depth", 16)) if hasattr(self, "data") else 16)
        eng.setdefault("uci_options", [])
        eng.setdefault("option_values", {})

    def _save(self, data: Optional[Dict[str, Any]] = None):
        if data is not None:
            self.data = data
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def save(self):
        self._save()

    def add_engine(self, name: str, path: str, probe_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        abs_path = os.path.abspath(path)
        if probe_info is None:
            probe_info = probe_uci_engine_sync(abs_path)

        uci_opts = probe_info.get("uci_options", [])
        default_vals: Dict[str, Any] = {}
        for opt in uci_opts:
            if opt["type"] != "button":
                default_vals[opt["name"]] = opt.get("default")

        # Sensible defaults for MultiPV / Threads / Hash if supported
        if "MultiPV" in default_vals and int(default_vals["MultiPV"]) < 2:
            default_vals["MultiPV"] = 2
        if "Threads" in default_vals and int(default_vals["Threads"]) < 2:
            default_vals["Threads"] = 2
        if "Hash" in default_vals and int(default_vals["Hash"]) < 64:
            default_vals["Hash"] = 128

        clean_name = name.strip() or prettify_engine_name(abs_path)
        version = probe_info.get("version") or extract_version_from_id(probe_info.get("id_name", ""), abs_path)
        elo = guess_default_elo(clean_name, probe_info.get("id_name", ""))

        # If Maia or Rodent, Nodes=3 or Depth=14 is often great; keep Depth=16 default unless Maia
        is_maia = "maia" in clean_name.lower()
        search_mode = "Nodes" if is_maia else "Depth"
        search_value = 1 if is_maia else int(self.data["settings"].get("depth", 16))

        for existing in self.data["engines"]:
            if os.path.normcase(existing["path"]) == os.path.normcase(abs_path):
                if name.strip():
                    existing["name"] = name.strip()
                if uci_opts:
                    existing["uci_options"] = uci_opts
                    for k, v in default_vals.items():
                        existing["option_values"].setdefault(k, v)
                if version and version != "?":
                    existing["version"] = version
                self.data["active_engine_id"] = existing["id"]
                self.save()
                return existing

        engine = {
            "id": str(uuid.uuid4())[:8],
            "name": clean_name,
            "path": abs_path,
            "version": version,
            "elo": elo,
            "search_mode": search_mode,
            "search_value": search_value,
            "uci_options": uci_opts,
            "option_values": default_vals,
        }
        self.data["engines"].append(engine)
        self.data["active_engine_id"] = engine["id"]
        self.save()
        return engine

    def get_engine(self, engine_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not engine_id:
            return None
        for e in self.data["engines"]:
            if e["id"] == engine_id:
                return e
        return None

    def get_active_engine(self) -> Optional[Dict[str, Any]]:
        return self.get_engine(self.data.get("active_engine_id"))

    def set_active_engine(self, engine_id: str) -> bool:
        eng = self.get_engine(engine_id)
        if not eng:
            return False
        self.data["active_engine_id"] = engine_id
        # Sync global settings summary for extension popup
        ov = eng.get("option_values", {})
        if "MultiPV" in ov:
            self.data["settings"]["multipv"] = int(ov["MultiPV"])
        if eng.get("search_mode") == "Depth":
            self.data["settings"]["depth"] = int(eng.get("search_value", 16))
        self.save()
        return True

    def remove_engine(self, engine_id: str):
        self.data["engines"] = [e for e in self.data["engines"] if e["id"] != engine_id]
        for slot in self.data.get("keybinds", []):
            if slot.get("engine_id") == engine_id:
                slot["engine_id"] = ""
        sched = self.data.get("session_scheduler")
        if isinstance(sched, dict):
            if sched.get("win_engine_id") == engine_id:
                sched["win_engine_id"] = ""
            if sched.get("lose_engine_id") == engine_id:
                sched["lose_engine_id"] = ""
        if self.data["active_engine_id"] == engine_id:
            self.data["active_engine_id"] = (
                self.data["engines"][0]["id"] if self.data["engines"] else None
            )
        self.save()

    def update_settings(self, **kwargs):
        for k, v in kwargs.items():
            if k in self.data["settings"]:
                self.data["settings"][k] = v
        # Also mirror into active engine if applicable
        active = self.get_active_engine()
        if active:
            if "multipv" in kwargs and "MultiPV" in active.get("option_values", {}):
                active["option_values"]["MultiPV"] = int(kwargs["multipv"])
            if "depth" in kwargs and active.get("search_mode") == "Depth":
                active["search_value"] = int(kwargs["depth"])
            if "threads" in kwargs and "Threads" in active.get("option_values", {}):
                active["option_values"]["Threads"] = int(kwargs["threads"])
            if "hash" in kwargs and "Hash" in active.get("option_values", {}):
                active["option_values"]["Hash"] = int(kwargs["hash"])
        self.save()


class UCIEngineManager:
    """Async UCI protocol engine controller with full custom UCI option & personality support."""

    DEPTH_RE = re.compile(r"\bdepth\s+(\d+)")
    MULTIPV_RE = re.compile(r"\bmultipv\s+(\d+)")
    SCORE_RE = re.compile(r"\bscore\s+(cp|mate)\s+(-?\d+)")
    PV_RE = re.compile(r"\bpv\s+([a-h][1-8][a-h][1-8][qrbn]?(?:\s+[a-h][1-8][a-h][1-8][qrbn]?)*)")
    OPTION_RE = re.compile(r"^option\s+name\s+(.+?)\s+type\s+")

    def __init__(self, config: ConfigStore, on_log: Optional[Callable[[str], None]] = None):
        self.config = config
        self.on_log = on_log or (lambda msg: None)
        self.process: Optional[asyncio.subprocess.Process] = None
        self.current_engine_id: Optional[str] = None
        self.reader_task: Optional[asyncio.Task] = None
        self.current_fen: Optional[str] = None
        self.current_request_id: Optional[str] = None
        self.last_fen: Optional[str] = None
        self.latest_lines: Dict[int, Dict[str, Any]] = {}
        self.supported_options: Dict[str, Dict[str, Any]] = {}
        self.on_analysis_callback: Optional[Callable[[Dict[str, Any]], Any]] = None
        self._lock = asyncio.Lock()
        self._ready_event = asyncio.Event()
        self._suppress_output = False
        self._searching = False
        self._last_emit_ts = 0.0
        self._last_emit_best: Optional[str] = None
        self._last_emit_depth = -1
        self._emit_min_interval = 0.08
        self._warm_pool: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._max_warm_engines = 2

    def log(self, msg: str):
        self.on_log(msg)

    async def start_active_engine(self) -> bool:
        async with self._lock:
            return await self._start_active_engine_unlocked()

    async def _start_active_engine_unlocked(self) -> bool:
        engine = self.config.get_active_engine()
        if not engine:
            self.log("No active engine selected.")
            return False

        if not os.path.isfile(engine["path"]):
            self.log(f"Engine file not found: {engine['path']}")
            return False

        if os.name == "nt" and not engine["path"].lower().endswith((".exe", ".bat", ".cmd")):
            self.log(
                f"Warning: '{os.path.basename(engine['path'])}' is not a Windows .exe file. "
                "For Leela (Lc0), select lc0.exe instead of the .pb weights file."
            )

        target_id = engine["id"]
        if (
            self.process
            and self.process.returncode is None
            and self.current_engine_id == target_id
        ):
            return True

        # Park the currently running engine in the warm pool before switching
        await self._park_current_engine_unlocked()

        # Restore target engine from warm pool if still alive
        warm = self._warm_pool.pop(target_id, None)
        if warm and warm.get("process") and warm["process"].returncode is None:
            self.process = warm["process"]
            self.reader_task = warm.get("reader_task")
            self.supported_options = warm.get("supported_options", {})
            self.current_engine_id = target_id
            self._searching = False
            self._suppress_output = False
            if self.reader_task is None or self.reader_task.done():
                self.reader_task = asyncio.create_task(self._read_stdout_loop())
            await self._apply_options_unlocked()
            self.log(f"Switched instantly to warm engine: {engine['name']}")
            return True
        elif warm:
            await self._terminate_entry(warm.get("process"), warm.get("reader_task"))

        self.supported_options = {}

        try:
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            engine_dir = os.path.dirname(engine["path"])
            self.process = await asyncio.create_subprocess_exec(
                engine["path"],
                cwd=engine_dir,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                creationflags=creationflags,
            )
            self.current_engine_id = engine["id"]
            self.log(f"Started engine: {engine['name']}")

            await self._send("uci")
            await self._wait_for("uciok", timeout=10.0)

            # Update cached uci_options on the engine record if newly discovered
            if self.supported_options:
                engine["uci_options"] = list(self.supported_options.values())
                for opt in engine["uci_options"]:
                    if opt["type"] != "button":
                        engine["option_values"].setdefault(opt["name"], opt.get("default"))
                self.config.save()

            await self._apply_options_unlocked()

            self.reader_task = asyncio.create_task(self._read_stdout_loop())
            self._searching = False
            return True
        except Exception as e:
            self.log(f"Failed to start engine: {e}")
            await self._stop_process_unlocked()
            return False

    async def apply_options(self):
        async with self._lock:
            if self.process and self.process.returncode is None:
                await self._send("stop")
                await self._apply_options_unlocked()

    async def trigger_uci_button(self, button_name: str):
        async with self._lock:
            if self.process and self.process.returncode is None:
                await self._send("stop")
                await self._send(f"setoption name {button_name}")
                await self._send("isready")
                await self._wait_for("readyok", timeout=5.0)
                self.log(f"Triggered UCI button: {button_name}")

    async def _apply_options_unlocked(self):
        engine = self.config.get_active_engine()
        if not engine:
            return

        option_values = engine.get("option_values", {})
        uci_specs = {o["name"]: o for o in engine.get("uci_options", [])}

        # Apply every saved UCI option (PersonalityFile, UCI_LimitStrength, UCI_Elo, Hash, Threads, MultiPV, etc.)
        for opt_name, val in option_values.items():
            if self.supported_options and opt_name not in self.supported_options:
                continue
            spec = uci_specs.get(opt_name, {})
            opt_type = spec.get("type", "")
            if opt_type == "button":
                continue

            if opt_type == "check":
                str_val = "true" if bool(val) else "false"
            elif opt_type == "string":
                str_val = str(val).strip()
                if not str_val:
                    # Only send empty if different from default
                    if spec.get("default", "") == "":
                        continue
                    str_val = "<empty>"
            else:
                str_val = str(val)

            await self._send(f"setoption name {opt_name} value {str_val}")

        await self._send("isready")
        await self._wait_for("readyok", timeout=8.0)

    async def analyze_fen(
        self,
        fen: str,
        depth: Optional[int] = None,
        multipv: Optional[int] = None,
        request_id: Optional[str] = None,
    ):
        self.last_fen = fen
        async with self._lock:
            engine = self.config.get_active_engine()
            if not engine:
                return

            if not self.process or self.process.returncode is not None or self.current_engine_id != engine["id"]:
                ok = await self._start_active_engine_unlocked()
                if not ok:
                    return

            # Suppress stale info/bestmove lines only when interrupting an active search
            if self._searching:
                self._suppress_output = True
                self._ready_event.clear()
                await self._send("stop")
                await self._send("isready")
                try:
                    await asyncio.wait_for(self._ready_event.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    pass
                self._searching = False

            if multipv is not None:
                cur_mp = int(engine.get("option_values", {}).get("MultiPV", 2))
                if int(multipv) != cur_mp:
                    engine.setdefault("option_values", {})["MultiPV"] = int(multipv)
                    self.config.save()
                    await self._send(f"setoption name MultiPV value {int(multipv)}")

            self.current_fen = fen
            self.current_request_id = request_id
            self.latest_lines = {}
            self._last_emit_ts = 0.0
            self._last_emit_best = None
            self._last_emit_depth = -1
            self._suppress_output = False
            await self._send(f"position fen {fen}")

            mode = engine.get("search_mode", "Depth")
            val = int(depth if depth is not None else engine.get("search_value", 16))
            val = max(1, val)

            self._searching = True
            if mode == "Nodes":
                await self._send(f"go nodes {val}")
            elif mode == "Time":
                await self._send(f"go movetime {val * 1000}")
            else:
                # Depth mode with safety cap from global movetime if > 0
                movetime_sec = float(self.config.data["settings"].get("movetime", 2))
                if movetime_sec > 0:
                    await self._send(f"go depth {val} movetime {int(movetime_sec * 1000)}")
                else:
                    await self._send(f"go depth {val}")

    async def reanalyze_last(self):
        if self.last_fen:
            await self.analyze_fen(self.last_fen, request_id=self.current_request_id)

    async def stop_search(self):
        async with self._lock:
            self._suppress_output = True
            self.current_request_id = None
            if self.process and self.process.returncode is None and self._searching:
                await self._send("stop")
            self._searching = False

    async def shutdown(self):
        async with self._lock:
            await self._stop_process_unlocked()
            for entry in list(self._warm_pool.values()):
                await self._terminate_entry(entry.get("process"), entry.get("reader_task"))
            self._warm_pool.clear()

    async def _park_current_engine_unlocked(self):
        if not self.process or self.process.returncode is not None or not self.current_engine_id:
            await self._stop_process_unlocked()
            return
        if self._searching:
            self._suppress_output = True
            self._ready_event.clear()
            try:
                await self._send("stop")
                await self._send("isready")
                await asyncio.wait_for(self._ready_event.wait(), timeout=1.0)
            except Exception:
                pass
            self._searching = False

        self._warm_pool[self.current_engine_id] = {
            "process": self.process,
            "reader_task": self.reader_task,
            "supported_options": self.supported_options,
        }
        self._warm_pool.move_to_end(self.current_engine_id)
        self.process = None
        self.reader_task = None
        self.current_engine_id = None
        self.supported_options = {}

        while len(self._warm_pool) > self._max_warm_engines:
            _, oldest = self._warm_pool.popitem(last=False)
            await self._terminate_entry(oldest.get("process"), oldest.get("reader_task"))

    async def _terminate_entry(
        self,
        proc: Optional[asyncio.subprocess.Process],
        reader_task: Optional[asyncio.Task],
    ):
        if reader_task:
            reader_task.cancel()
            try:
                await reader_task
            except asyncio.CancelledError:
                pass
        if proc:
            try:
                if proc.returncode is None and proc.stdin:
                    proc.stdin.write(b"quit\n")
                    await proc.stdin.drain()
                    try:
                        await asyncio.wait_for(proc.wait(), timeout=1.5)
                    except asyncio.TimeoutError:
                        proc.kill()
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    async def _stop_process_unlocked(self):
        await self._terminate_entry(self.process, self.reader_task)
        self.process = None
        self.reader_task = None
        self.current_engine_id = None
        self._searching = False

    async def _send(self, cmd: str):
        if self.process and self.process.stdin:
            self.process.stdin.write((cmd + "\n").encode("utf-8"))
            await self.process.stdin.drain()

    async def _wait_for(self, token: str, timeout: float = 5.0):
        if not self.process or not self.process.stdout:
            return
        async def _reader():
            while True:
                line = await self.process.stdout.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="ignore").strip()
                parsed = parse_uci_option_line(text)
                if parsed:
                    self.supported_options[parsed["name"]] = parsed
                if token in text:
                    break
                elif text and not text.startswith(("id ", "option ")):
                    self.log(f"[Engine] {text}")
        await asyncio.wait_for(_reader(), timeout=timeout)

    async def _read_stdout_loop(self):
        if not self.process or not self.process.stdout:
            return
        try:
            while True:
                raw = await self.process.stdout.readline()
                if not raw:
                    break
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue

                if line == "readyok":
                    self._ready_event.set()
                    continue

                if self._suppress_output:
                    continue

                if line.startswith("info") and " pv " in line and " score " in line:
                    d_m = self.DEPTH_RE.search(line)
                    s_m = self.SCORE_RE.search(line)
                    p_m = self.PV_RE.search(line)
                    if d_m and s_m and p_m:
                        mp_m = self.MULTIPV_RE.search(line)
                        depth = int(d_m.group(1))
                        multipv = int(mp_m.group(1)) if mp_m else 1
                        score_type = s_m.group(1)
                        score_val = int(s_m.group(2))
                        pv_moves = p_m.group(1).split()

                        fen_parts = (self.current_fen or "").split()
                        turn = fen_parts[1] if len(fen_parts) > 1 else "w"
                        white_score = -score_val if turn == "b" else score_val

                        self.latest_lines[multipv] = {
                            "rank": multipv,
                            "depth": depth,
                            "score_type": score_type,
                            "score": white_score,
                            "move": pv_moves[0],
                            "pv": pv_moves[:6],
                        }
                        # Throttle non-final updates to avoid flooding WebSocket/UI redraws
                        now = time.monotonic()
                        top = self.latest_lines.get(1)
                        top_move = top["move"] if top else None
                        top_depth = top["depth"] if top else -1
                        if (
                            top_move != self._last_emit_best
                            or top_depth > self._last_emit_depth
                            or (now - self._last_emit_ts) >= self._emit_min_interval
                        ):
                            self._last_emit_ts = now
                            self._last_emit_best = top_move
                            self._last_emit_depth = top_depth
                            await self._emit_update(final=False)

                elif line.startswith("bestmove"):
                    self._searching = False
                    parts = line.split()
                    best = parts[1] if len(parts) > 1 else None
                    if best and best != "(none)":
                        if 1 not in self.latest_lines:
                            self.latest_lines[1] = {
                                "rank": 1,
                                "depth": 0,
                                "score_type": "cp",
                                "score": 0,
                                "move": best,
                                "pv": [best],
                            }
                        await self._emit_update(final=True, bestmove=best)
                    else:
                        await self._emit_update(final=True, bestmove=None)
                elif not line.startswith(("info ", "id ", "option ", "uciok", "readyok")):
                    self.log(f"[Engine] {line}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self.log(f"Engine reader error: {e}")

    async def _emit_update(self, final: bool = False, bestmove: Optional[str] = None):
        if not self.on_analysis_callback:
            return
        ordered: List[Dict[str, Any]] = [
            self.latest_lines[k] for k in sorted(self.latest_lines.keys())
        ]
        payload = {
            "type": "analysis",
            "fen": self.current_fen,
            "request_id": self.current_request_id,
            "final": final,
            "bestmove": bestmove if final else (ordered[0]["move"] if ordered else None),
            "lines": ordered,
            "engine": self.config.get_active_engine(),
        }
        res = self.on_analysis_callback(payload)
        if asyncio.iscoroutine(res):
            await res


class StockfishEvalSnapshot:
    """Dedicated, lightweight Stockfish evaluator that runs on-demand per unique FEN.

    Runs independently of the active playing engine (no Elo limit, Threads=1, Hash=32 MB,
    MultiPV=1) so the mobile Eval Bar stays accurate and trustworthy even when the active
    engine is a weaker or personality-tuned engine (e.g., Maia, RodentIV).
    """

    DEPTH_RE = re.compile(r"\bdepth\s+(\d+)")
    SCORE_RE = re.compile(r"\bscore\s+(cp|mate)\s+(-?\d+)")
    PV_RE = re.compile(r"\bpv\s+(.+)$")

    def __init__(
        self,
        config: ConfigStore,
        on_log: Optional[Callable[[str], None]] = None,
        eval_depth: int = 14,
        movetime_ms: int = 800,
        threads: int = 1,
        hash_mb: int = 32,
        cache_size: int = 256,
    ):
        self.config = config
        self.on_log = on_log or (lambda msg: None)
        self.eval_depth = max(6, int(eval_depth))
        self.movetime_ms = max(200, int(movetime_ms))
        self.threads = max(1, int(threads))
        self.hash_mb = max(16, int(hash_mb))
        self.cache_size = max(16, int(cache_size))

        self.process: Optional[asyncio.subprocess.Process] = None
        self.engine_path: Optional[str] = None
        self.engine_name: str = ""
        self.supported_options: Dict[str, Dict[str, Any]] = {}

        self._lock = asyncio.Lock()
        self._worker_task: Optional[asyncio.Task] = None
        self._pending_fen: Optional[str] = None
        self._analyzing_fen: Optional[str] = None
        self._cancel_requested: bool = False
        self._shutdown: bool = False
        self._cache: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._unavailable_logged: bool = False

        self.last_eval: Optional[Dict[str, Any]] = None

    def log(self, msg: str):
        self.on_log(msg)

    def resolve_engine(self) -> Tuple[Optional[str], str]:
        """Find a full-strength Stockfish executable (preferring pure Stockfish)."""
        # 1. Check configured engines (pure Stockfish first, excluding Fairy-Stockfish)
        fallback_match: Optional[Tuple[str, str]] = None
        for eng in self.config.data.get("engines", []):
            path = str(eng.get("path", "")).strip()
            if not path or not os.path.isfile(path):
                continue
            combined = f"{eng.get('name', '')} {eng.get('id_name', '')} {os.path.basename(path)}".lower()
            if "stockfish" in combined:
                label = str(eng.get("id_name") or eng.get("name") or "Stockfish").strip()
                if "fairy" not in combined:
                    return path, label
                if fallback_match is None:
                    fallback_match = (path, label)

        # 2. Fallback: scan <project_root>/stockfish/ directory
        base_dirs = []
        if getattr(sys, "frozen", False):
            base_dirs.append(os.path.dirname(os.path.abspath(sys.executable)))
        base_dirs.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

        for root_dir in base_dirs:
            sf_dir = os.path.join(root_dir, "stockfish")
            if not os.path.isdir(sf_dir):
                continue
            try:
                for entry in sorted(os.listdir(sf_dir)):
                    full = os.path.join(sf_dir, entry)
                    if os.path.isfile(full) and (
                        (os.name == "nt" and entry.lower().endswith(".exe"))
                        or (os.name != "nt" and os.access(full, os.X_OK))
                    ):
                        return full, "Stockfish"
            except OSError:
                continue

        if fallback_match:
            return fallback_match
        return None, ""

    def get_public_state(self) -> Dict[str, Any]:
        if self.last_eval:
            state = dict(self.last_eval)
            if self._analyzing_fen or self._pending_fen:
                state["status"] = "analyzing"
                state["is_stale"] = (
                    state.get("fen") != (self._pending_fen or self._analyzing_fen)
                )
            else:
                state["status"] = "ready"
                state["is_stale"] = False
            return state

        path, name = (self.engine_path, self.engine_name)
        if not path:
            path, name = self.resolve_engine()
        if not path:
            return {"status": "unavailable", "engine_name": "", "is_stale": False}
        if self._analyzing_fen or self._pending_fen:
            return {"status": "analyzing", "engine_name": name, "is_stale": True}
        return {"status": "idle", "engine_name": name, "is_stale": False}

    def schedule(self, fen: str):
        """Schedule an on-demand Stockfish snapshot for the given FEN."""
        if self._shutdown:
            return
        fen = (fen or "").strip()
        if not fen or len(fen.split()) < 2:
            return

        # Cache hit: return exact evaluation instantly without waking Stockfish
        if fen in self._cache:
            self._cache.move_to_end(fen)
            self.last_eval = dict(self._cache[fen])
            self._pending_fen = None
            if self._analyzing_fen and self._analyzing_fen != fen:
                self._cancel_requested = True
            return

        # Already working on or queued for this exact FEN
        if fen == self._analyzing_fen or fen == self._pending_fen:
            return

        self._pending_fen = fen
        if self._analyzing_fen and self._analyzing_fen != fen:
            self._cancel_requested = True

        if not self._worker_task or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop())

    async def _worker_loop(self):
        try:
            while not self._shutdown:
                fen = self._pending_fen
                if not fen:
                    break
                self._pending_fen = None
                self._cancel_requested = False
                self._analyzing_fen = fen
                try:
                    await self._evaluate_one(fen)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    self.log(f"[EvalSnapshot] Evaluation error: {e}")
                finally:
                    self._analyzing_fen = None
        except asyncio.CancelledError:
            pass

    async def _ensure_started(self) -> bool:
        async with self._lock:
            if self.process and self.process.returncode is None:
                return True

            path, name = self.resolve_engine()
            if not path:
                if not self._unavailable_logged:
                    self.log("[EvalSnapshot] Stockfish executable not found; mobile Eval Bar will fall back.")
                    self._unavailable_logged = True
                return False

            self._unavailable_logged = False
            self.engine_path = path
            self.engine_name = name
            self.supported_options = {}

            try:
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                self.process = await asyncio.create_subprocess_exec(
                    path,
                    cwd=os.path.dirname(path),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                    creationflags=creationflags,
                )
                await self._send("uci")
                id_name = await self._wait_for_uciok(timeout=10.0)
                if id_name:
                    self.engine_name = id_name

                if "Threads" in self.supported_options:
                    await self._send(f"setoption name Threads value {self.threads}")
                if "Hash" in self.supported_options:
                    await self._send(f"setoption name Hash value {self.hash_mb}")
                if "MultiPV" in self.supported_options:
                    await self._send("setoption name MultiPV value 1")
                if "UCI_LimitStrength" in self.supported_options:
                    await self._send("setoption name UCI_LimitStrength value false")

                await self._send("isready")
                await self._wait_for_line("readyok", timeout=8.0)
                self.log(f"[EvalSnapshot] Ready: {self.engine_name} (D{self.eval_depth}, {self.movetime_ms}ms, {self.threads}T)")
                return True
            except Exception as e:
                self.log(f"[EvalSnapshot] Failed to start Stockfish: {e}")
                await self._stop_process_unlocked()
                return False

    async def _evaluate_one(self, fen: str):
        if not await self._ensure_started():
            return
        if not self.process or not self.process.stdout or self.process.returncode is not None:
            return

        # Sync engine before new position
        await self._send("stop")
        await self._send("isready")
        await self._wait_for_line("readyok", timeout=3.0)

        fen_parts = fen.split()
        turn = fen_parts[1] if len(fen_parts) > 1 else "w"

        await self._send(f"position fen {fen}")
        await self._send(f"go depth {self.eval_depth} movetime {self.movetime_ms}")

        best_info: Optional[Dict[str, Any]] = None
        best_move: str = ""
        stop_sent = False

        while not self._shutdown:
            if self._cancel_requested and not stop_sent:
                await self._send("stop")
                stop_sent = True

            try:
                raw = await asyncio.wait_for(self.process.stdout.readline(), timeout=2.5)
            except asyncio.TimeoutError:
                if not stop_sent:
                    await self._send("stop")
                    stop_sent = True
                else:
                    break
                continue

            if not raw:
                break
            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            if line.startswith("info") and " score " in line:
                s_m = self.SCORE_RE.search(line)
                if s_m:
                    d_m = self.DEPTH_RE.search(line)
                    p_m = self.PV_RE.search(line)
                    depth = int(d_m.group(1)) if d_m else 0
                    score_type = s_m.group(1)
                    score_val = int(s_m.group(2))
                    white_score = -score_val if turn == "b" else score_val
                    pv_moves = p_m.group(1).split() if p_m else []
                    if pv_moves:
                        best_move = pv_moves[0]
                    best_info = {
                        "fen": fen,
                        "depth": depth,
                        "score_type": score_type,
                        "score": white_score,
                        "best_move": best_move,
                        "engine_name": self.engine_name or "Stockfish",
                        "status": "analyzing",
                        "is_stale": False,
                        "timestamp": time.time(),
                    }
                    # Publish intermediate result early once reasonably deep (and not cancelled)
                    if not self._cancel_requested and (depth >= 8 or score_type == "mate"):
                        self.last_eval = dict(best_info)

            elif line.startswith("bestmove"):
                parts = line.split()
                bm = parts[1] if len(parts) > 1 else ""
                if bm and bm != "(none)":
                    best_move = bm
                if best_info is not None:
                    best_info["best_move"] = best_move
                    best_info["status"] = "ready"
                    best_info["is_stale"] = False
                    best_info["timestamp"] = time.time()
                    if not self._cancel_requested:
                        self._store_cache(fen, best_info)
                        self.last_eval = dict(best_info)
                break

    def _store_cache(self, fen: str, entry: Dict[str, Any]):
        self._cache[fen] = dict(entry)
        self._cache.move_to_end(fen)
        while len(self._cache) > self.cache_size:
            self._cache.popitem(last=False)

    async def _send(self, cmd: str):
        if self.process and self.process.stdin and self.process.returncode is None:
            self.process.stdin.write((cmd + "\n").encode("utf-8"))
            await self.process.stdin.drain()

    async def _wait_for_uciok(self, timeout: float = 10.0) -> str:
        id_name = ""

        async def _reader():
            nonlocal id_name
            if not self.process or not self.process.stdout:
                return
            while True:
                raw = await self.process.stdout.readline()
                if not raw:
                    break
                text = raw.decode("utf-8", errors="ignore").strip()
                if text.startswith("id name "):
                    id_name = text[len("id name "):].strip()
                parsed = parse_uci_option_line(text)
                if parsed:
                    self.supported_options[parsed["name"]] = parsed
                if text == "uciok":
                    break

        await asyncio.wait_for(_reader(), timeout=timeout)
        return id_name

    async def _wait_for_line(self, token: str, timeout: float = 5.0):
        async def _reader():
            if not self.process or not self.process.stdout:
                return
            while True:
                raw = await self.process.stdout.readline()
                if not raw:
                    break
                text = raw.decode("utf-8", errors="ignore").strip()
                if text == token:
                    break

        await asyncio.wait_for(_reader(), timeout=timeout)

    async def shutdown(self):
        self._shutdown = True
        self._cancel_requested = True
        self._pending_fen = None
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await asyncio.wait_for(self._worker_task, timeout=1.5)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
        async with self._lock:
            await self._stop_process_unlocked()

    async def _stop_process_unlocked(self):
        if self.process and self.process.returncode is None:
            try:
                await self._send("stop")
                await self._send("quit")
                await asyncio.wait_for(self.process.wait(), timeout=2.0)
            except Exception:
                try:
                    self.process.terminate()
                except Exception:
                    pass
        self.process = None
