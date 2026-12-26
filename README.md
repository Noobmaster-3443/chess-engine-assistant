<a id="top"></a>

# Chess Engine Studio & Chess.com Overlay

**[English](#en)** | **[ภาษาไทย](#th)**

---

<a id="en"></a>

## English

A local UCI chess engine manager (**Chess Engine Studio**) paired with a lightweight **Chess.com** browser extension. Manage multiple chess engines with custom personalities and ELO limits, switch engines instantly with **global keybinds**, and view real-time evaluation bars, best-move arrows, and toast notifications directly on the board.

### Key Features

- **Multi-Engine UCI Manager (`local_engine_server/`)**
  - Add individual engine binaries (`.exe`) or scan an entire folder at once (Stockfish, Maia, Lc0, Rodent IV, Rodent NNUE, Fairy-Stockfish, RubiChess, Komodo, etc.).
  - Automatically probes and renders every UCI option supported by each engine (`Hash`, `Threads`, `MultiPV`, `UCI_LimitStrength`, `UCI_Elo`, `PersonalityFile`, `WeightsFile`, `NNUE`, `UseBook`, `Taunting`, action buttons like `Clear Hash`, and more).
  - Supports **Depth**, **Time (seconds)**, and **Nodes** search modes per engine.
  - Responsive split-pane layout with search filtering, engine cards (`ELO`, `LIMIT`, `VER`, slot keybind badge), and a collapsible log drawer.
- **4 Synchronized Themes**
  - Switch live between **Obsidian Emerald** (default), **Midnight Sapphire**, **Classic Walnut**, and **Pearl Light** — automatically synced between the desktop app and the browser extension (popup, evaluation bar, arrows, HUD pill, and toast notifications).
- **Engine Slot Keybinds & Toast Notifications**
  - Assign up to **6 customizable engine slots** (`Alt+1`–`Alt+6` by default) via the **`⌨ Keybinds`** button or `View → Keybinds`.
  - Record custom key combinations (press `Esc` to cancel) with duplicate keybind warnings.
  - Built-in Windows **Global Hotkeys** (`RegisterHotKey` via `ctypes`, zero extra dependencies) let you switch engines even while focused on **Chess.com** (requires `Ctrl`/`Alt`/`Win` or `F1`–`F12` so normal typing is never interrupted).
  - Shows non-blocking **Toast Notifications** on both the desktop app and Chess.com when switching engines.
  - Also includes clickable **Quick Slots** inside the extension popup.
- **Real-Time Chess.com Overlay (`browser_extension/`)**
  - Zero-blur SVG best-move arrows (1–3 lines via `MultiPV`) and target reticles.
  - Side **Evaluation Bar** (auto-flips with board orientation) and frosted-glass bottom **HUD Pill** with live Auto-Play state chip.
  - Accessible popup controls with toggle switches, turn override (`Auto` / `White` / `Black`), depth & lines settings, theme swatches, and live top lines.
- **Quick Move (Keys `1`–`3`)**
  - Optional toggle in the extension popup to execute suggested line `#1`, `#2`, or `#3` with a single keypress.
  - Stale-arrow guard prevents moving right after a board update until fresh analysis arrives.
- **Auto-Play System (Bot / Practice)** *(v1.9.0)*
  - State machine (`OFF` → `WAITING_TURN` → `THINKING` → `DELAY` → `MOVING` → `VERIFYING` → `GAME_OVER` → `NEXT_GAME_WAIT` → `TRANSITIONING` → `STOPPED`) with **OFF by default** unless Persistent mode is enabled.
  - End-to-end `request_id` correlation + UCI `stop`/`isready`/`readyok` output suppression to eliminate stale `info`/`bestmove` leaks across positions.
  - **Realistic Time Control Profiles:** **Bullet**, **Blitz**, **Rapid**, **Fast**, and **Custom** with game-phase pacing (opening / middlegame / endgame), bell-curve jitter, eval-gap complexity scaling, occasional deep-think pauses, and clock-aware time-scramble speedup.
  - Optional MultiPV weighted move selection within `Max CP Loss`.
  - **Persistent Auto-Play:** keeps Auto-Play armed across page reloads, game ends, brief disconnects, and board transitions (explicit `Esc` / `Alt+A` turns it off).
  - **Auto Next Game:** automatically clicks **New Game** or **Rematch** after a configurable delay with a `Max Games` safety cap (`0 = unlimited`) and one automatic retry.
  - Post-move FEN verification with one automatic retry, promotion polling, and `playingAs`/`gameOver` detection.
  - *Note: Intended for playing against bots, practice modes, and test boards.*
- **Easy Launch (Standalone `.exe` or Script)**
  - Run `ChessEngineStudio.exe` directly with one click (no terminal required), or build it anytime with `build_exe.bat`.
  - Also supports launching via `Start_Chess_Engine_Studio.vbs` (windowless) or `Start_Chess_Engine_Studio.bat`.
  - When running as `ChessEngineStudio.exe` from the project root, it automatically reuses `local_engine_server/config.json` (or creates a portable `config.json` next to the `.exe`).

### Prerequisites

- **Windows** (recommended for `.exe` engines and Global Hotkeys).
- **UCI Chess Engine binaries (`.exe`)** — binaries and weights are excluded from Git via `.gitignore`.
- **Google Chrome** or **Microsoft Edge** (for the browser extension).
- **Python 3** (only needed if running from source or rebuilding `ChessEngineStudio.exe`, with `Add Python to PATH` enabled).

### Installation & Usage

#### 1. Start Chess Engine Studio

- **Option A — Standalone `.exe` (Easiest):**
  - Double-click **`ChessEngineStudio.exe`** (if built in the project root).
- **Option B — Build `.exe` yourself:**
  - Double-click **`build_exe.bat`** (auto-installs PyInstaller if missing and creates `ChessEngineStudio.exe` in the project root).
- **Option C — Run from source:**
  1. Install the required dependency (first time only):
     ```bash
     pip install -r local_engine_server/requirements.txt
     ```
  2. Double-click **`Start_Chess_Engine_Studio.vbs`** (no console window), or run:
     ```bash
     python local_engine_server/server.py
     ```
- Click **`🖥 ไอคอนหน้าจอ`** in the top-right corner of the app to create a Desktop shortcut (points directly to `.exe` when running frozen, or the `.vbs` launcher when running from source).

#### 2. Install the Browser Extension

1. Open `chrome://extensions` (Chrome) or `edge://extensions` (Edge).
2. Enable **Developer mode** in the top-right corner.
3. Click **Load unpacked** and select the **`browser_extension`** folder.
4. Open a game or analysis board on **Chess.com** — the status pill in the app and extension popup will turn green when connected to `ws://127.0.0.1:8765`.

#### 3. Configure Engines, Themes & Keybinds

1. Click **`+ เพิ่มเอนจิน`** (or **`📁 สแกนโฟลเดอร์`**) to add your `.exe` engines.
2. Adjust **General settings** (`Display Name`, `Version`, `ELO`), **Search settings** (`Depth`, `Time`, `Nodes`), and **Advanced UCI options** on the right panel, then click **`บันทึกและใช้งานการตั้งค่านี้ (Save & Apply)`**.
3. Pick a theme from the **`ธีม`** dropdown in the top bar (or from the extension popup swatches).
4. Click **`⌨ Keybinds`** to assign engines to **Slots 1–6** and press **`กดปุ่ม...`** to record your preferred shortcut.

### Project Structure

```text
chess-engine-assistant/
├── browser_extension/              # Chrome/Edge MV3 extension for Chess.com
│   ├── manifest.json               # Extension manifest (v1.9.0)
│   ├── content.js                  # WebSocket client, overlay, Quick Move, Auto-Play & toast
│   ├── page_bridge.js              # MAIN-world board/FEN reader & move executor
│   ├── popup.html                  # Extension popup UI (4 themes, Auto-Play, quick slots)
│   ├── popup.js                    # Popup logic, Auto-Play controls & live engine lines
│   ├── styles.css                  # Eval bar, HUD pill, Auto-Play badge & toast styles
│   └── icons/                      # Extension & app icons (16/48/128px)
├── local_engine_server/            # Desktop app & local WebSocket UCI server
│   ├── server.py                   # Tkinter Studio GUI, themes, keybinds dialog & WS server
│   ├── engine_manager.py           # Async UCI controller, ConfigStore & frozen path resolver
│   ├── hotkey_manager.py           # Windows GlobalHotkeyManager (RegisterHotKey via ctypes)
│   ├── build_exe.py                # PyInstaller single-file .exe builder (PNG-to-ICO included)
│   ├── requirements.txt            # websockets>=12.0
│   ├── config.json                 # Local engine & keybind settings (machine-specific)
│   ├── Start_Chess_Engine_Studio.bat
│   └── Start_Chess_Engine_Studio.vbs
├── build_exe.bat                   # One-click script to build ChessEngineStudio.exe
├── Start_Chess_Engine_Studio.bat   # Launcher (with terminal)
├── Start_Chess_Engine_Studio.vbs   # Windowless launcher
└── LICENSE                         # MIT License
```

[Back to Top](#top)

---

<a id="th"></a>

## ภาษาไทย

โปรแกรมจัดการเอนจินหมากรุกส่วนตัวบนเครื่อง (**Chess Engine Studio**) ที่ทำงานคู่กับส่วนขยายเบราว์เซอร์สำหรับ **Chess.com** รองรับการปรับแต่ง Personality/ELO, **สลับเอนจินด้วย Keybinds (Global Hotkey)**, แสดงแถบวัดความได้เปรียบ (Eval Bar), ลูกศรแนะนำตาเดิน และ **แจ้งเตือน Toast** แบบเรียลไทม์

### ฟีเจอร์หลัก

- **ตัวจัดการเอนจิน UCI หลายตัว (`local_engine_server/`)**
  - เพิ่มไฟล์เอนจินทีละไฟล์ (`.exe`) หรือสแกนทั้งโฟลเดอร์ได้ทันที (เช่น Stockfish, Maia, Lc0, Rodent IV, Rodent NNUE, Fairy-Stockfish, RubiChess, Komodo ฯลฯ)
  - ดึงตัวเลือก UCI ทั้งหมดของเอนจินนั้นมาแสดงอัตโนมัติ (`Hash`, `Threads`, `MultiPV`, `UCI_LimitStrength`, `UCI_Elo`, `PersonalityFile`, `WeightsFile`, `NNUE`, `UseBook`, `Taunting`, ปุ่ม `Clear Hash` ฯลฯ)
  - ตั้งค่ารูปแบบการคิดแยกแต่ละเอนจินได้ทั้ง **Depth**, **Time (วินาที)** และ **Nodes**
  - หน้าต่างแบบ `grid` responsive พร้อมช่องค้นหา การ์ดเอนจิน (`ELO`, `LIMIT`, `VER`, badge คีย์ลัด) และหน้าต่างดู/ล้าง Log
- **ระบบธีม 4 สไตล์ (ซิงก์อัตโนมัติระหว่างโปรแกรมหลักและส่วนขยาย)**
  - **Obsidian Emerald** (ค่าเริ่มต้น), **Midnight Sapphire**, **Classic Walnut**, และ **Pearl Light**
  - เปลี่ยนได้สดทันทีโดยไม่ต้องรีสตาร์ท ซิงก์ทั้งหน้าต่างโปรแกรม, Popup, แถบ Eval Bar, ลูกศรบนกระดาน, HUD Pill และ Toast
- **ระบบ Keybinds สลับเอนจินแบบใส่สล็อต & แจ้งเตือน Toast**
  - กำหนดเอนจินใส่ **Slots 1–6** (ค่าเริ่มต้น `Alt+1`–`Alt+6`) ได้จากปุ่ม **`⌨ Keybinds`** หรือเมนู `View → ตั้งค่า Keybinds`
  - มีปุ่ม **`กดปุ่ม...`** สำหรับกดจับคีย์ลัดจริง (กด `Esc` ยกเลิกได้) พร้อมแจ้งเตือนเมื่อตั้งคีย์ซ้ำ
  - รองรับ **Global Hotkey** บน Windows (`RegisterHotKey` ผ่าน `ctypes` ไม่ต้องลงแพ็กเกจเพิ่ม) กดสลับเอนจินได้แม้กำลังโฟกัสหน้า **Chess.com** *(รองรับปุ่มที่มี `Ctrl`/`Alt`/`Win` หรือ `F1`–`F12` เพื่อไม่ให้แย่งปุ่มพิมพ์ปกติ)*
  - แสดง **Toast Notification** ทั้งในโปรแกรมหลักและบนหน้า Chess.com ทุกครั้งที่สลับเอนจิน
  - ใน Popup ของส่วนขยายมีแถบ **Quick Slots (Keybinds)** ให้กดสลับได้ด้วยคลิกเดียว
- **Overlay บน Chess.com แบบเรียลไทม์ (`browser_extension/`)**
  - ลูกศร SVG แนะนำตาเดิน 1–3 เส้น (`MultiPV`) พร้อมกรอบเล็งช่องแบบ zero-blur ลื่นไหลไม่หน่วง
  - แถบ **Eval Bar** ด้านข้าง (หมุนตามฝั่งกระดานอัตโนมัติ) และ **HUD Pill** แบบ frosted glass มุมขวาล่างพร้อมสถานะ Auto-Play
  - Popup ควบคุมครบครัน: สวิตช์เปิด/ปิดแต่ละส่วน, บังคับฝั่งเดิน (`Auto` / `White` / `Black`), Depth, จำนวนเส้น, ปุ่มเลือกธีม และรายการ Top Engine Lines
- **Quick Move (กดปุ่ม `1`–`3` เพื่อเดินไว)**
  - เปิดสวิตช์ใน Popup แล้วกดปุ่ม `1`, `2`, หรือ `3` เพื่อเดินตามเส้นแนะนำได้ทันที
  - มีระบบกัน *stale arrow* ไม่ให้เดินตาเก่าหลังกระดานเพิ่งเปลี่ยนจนกว่าผลวิเคราะห์ใหม่จะมา
- **ระบบเล่นอัตโนมัติ Auto-Play (สำหรับบอท / ฝึกซ้อม)** *(v1.9.0)*
  - ควบคุมด้วย State Machine (`OFF` → `WAITING_TURN` → `THINKING` → `DELAY` → `MOVING` → `VERIFYING` → `GAME_OVER` → `NEXT_GAME_WAIT` → `TRANSITIONING` → `STOPPED`) และ **ปิดเป็นค่าเริ่มต้น** เว้นแต่เปิดโหมด Persistent
  - ใช้ `request_id` เชื่อมต่อระหว่างส่วนขยายกับเซิร์ฟเวอร์ พร้อมกลไก `stop`/`isready`/`readyok` ตัดผลวิเคราะห์เก่าที่ค้างอยู่ทิ้งทั้งหมด
  - **โปรไฟล์เวลาคิดสมจริง:** **Bullet**, **Blitz**, **Rapid**, **Fast** และ **Custom** ปรับเวลาตามช่วงเกม (opening / middlegame / endgame), สุ่มแบบโค้งระฆัง, คูณตามความซับซ้อนของคะแนน, มีจังหวะหยุดคิดนานเป็นบางครั้ง และเร่งความเร็วอัตโนมัติเมื่อเวลาบนนาฬิกาเหลือน้อย
  - รองรับการสุ่มเลือกตาจาก MultiPV ภายใน `Max CP Loss`
  - **Persistent Auto-Play (เปิดค้างข้ามเกม):** จำสถานะข้ามการรีเฟรชหน้าและจบเกม (พักรอเกมใหม่แทนการปิด) โดยกด **`Esc`** หรือ **`Alt+A`** เพื่อปิดถาวรได้ทันที
  - **Auto Next Game:** กดปุ่ม **New Game** หรือ **Rematch** อัตโนมัติหลังจบเกม ตั้งเวลาหน่วง (`Delay`) และจำนวนเกมสูงสุด (`Max Games`, `0 = ไม่จำกัด`) พร้อม retry 1 ครั้ง
  - ตรวจสอบ FEN หลังเดินจริงพร้อม retry อัตโนมัติ 1 ครั้ง, รองรับ Promotion polling, และตรวจจับ `playingAs`/`gameOver`
  - *หมายเหตุ: แนะนำให้ใช้กับการเล่นกับบอท, โหมดฝึกซ้อม และกระดานทดสอบเท่านั้น*
- **เปิดใช้งานง่ายด้วยไฟล์ `.exe` เดียว**
  - เปิดผ่าน **`ChessEngineStudio.exe`** ได้ทันทีโดยไม่ต้องเปิด Terminal (สร้างใหม่ได้ทุกเมื่อด้วย `build_exe.bat`)
  - หรือเปิดจากสคริปต์ **`Start_Chess_Engine_Studio.vbs`** (ไม่มีหน้าต่างดำ) / **`Start_Chess_Engine_Studio.bat`**
  - เมื่อรัน `ChessEngineStudio.exe` จากโฟลเดอร์โปรเจกต์ จะอ่าน `local_engine_server/config.json` เดิมอัตโนมัติ (หากย้ายไปรันที่อื่นจะสร้าง `config.json` ข้างไฟล์ `.exe`)

### สิ่งที่ต้องเตรียมก่อนใช้งาน

- **Windows** (แนะนำสำหรับไฟล์เอนจิน `.exe` และ Global Hotkeys)
- **ไฟล์เอนจินหมากรุก (`.exe`)** — โฟลเดอร์เอนจินและ weights ถูกตั้ง ignore ใน `.gitignore`
- **Google Chrome** หรือ **Microsoft Edge** สำหรับติดตั้งส่วนขยาย
- **Python 3** (ใช้เฉพาะกรณีรันจากซอร์สโค้ดหรือต้องการ build `.exe` ใหม่ โดยติ๊ก `Add Python to PATH`)

### วิธีติดตั้งและใช้งาน

#### 1. เปิดโปรแกรม Chess Engine Studio

- **วิธีที่ 1 — เปิดไฟล์ `.exe` (ง่ายที่สุด):**
  - ดับเบิลคลิก **`ChessEngineStudio.exe`** ในโฟลเดอร์โปรเจกต์
- **วิธีที่ 2 — สร้างไฟล์ `.exe` เอง:**
  - ดับเบิลคลิก **`build_exe.bat`** (จะติดตั้ง PyInstaller ให้อัตโนมัติหากยังไม่มี และสร้าง `ChessEngineStudio.exe` ไว้ที่โฟลเดอร์หลัก)
- **วิธีที่ 3 — รันจากซอร์สโค้ด:**
  1. ติดตั้งไลบรารีที่จำเป็น (ครั้งแรกครั้งเดียว):
     ```bash
     pip install -r local_engine_server/requirements.txt
     ```
  2. ดับเบิลคลิก **`Start_Chess_Engine_Studio.vbs`** (ไม่มีหน้าต่างดำ) หรือรัน:
     ```bash
     python local_engine_server/server.py
     ```
- กดปุ่ม **`🖥 ไอคอนหน้าจอ`** มุมขวาบนเพื่อสร้างทางลัดบน Desktop (ชี้ตรงไปที่ `.exe` เมื่อรันจาก `.exe` หรือชี้ไปที่ `.vbs` เมื่อรันจากซอร์สโค้ด)

#### 2. ติดตั้งส่วนขยายเบราว์เซอร์ (Browser Extension)

1. เปิด `chrome://extensions` (Chrome) หรือ `edge://extensions` (Edge)
2. เปิด **Developer mode** (โหมดนักพัฒนา) มุมขวาบน
3. กด **Load unpacked** แล้วเลือกโฟลเดอร์ **`browser_extension`**
4. เข้าหน้ากระดานหรือหน้าวิเคราะห์บน **Chess.com** — สถานะจะเปลี่ยนเป็นสีเขียวเมื่อเชื่อมต่อกับ `ws://127.0.0.1:8765`

#### 3. ตั้งค่าเอนจิน ธีม และ Keybinds

1. กด **`+ เพิ่มเอนจิน`** (หรือ **`📁 สแกนโฟลเดอร์`**) เพื่อเพิ่มไฟล์ `.exe`
2. ปรับ **General settings** (`Display Name`, `Version`, `ELO`), **Search settings** (`Depth`, `Time`, `Nodes`) และ **Advanced UCI options** ทางด้านขวา แล้วกด **`บันทึกและใช้งานการตั้งค่านี้ (Save & Apply)`**
3. เลือกธีมที่ต้องการจากช่อง **`ธีม`** ด้านบนขวา (หรือเลือกจาก Popup ของส่วนขยาย)
4. กด **`⌨ Keybinds`** เพื่อจับคู่เอนจินเข้ากับ **Slots 1–6** และกด **`กดปุ่ม...`** เพื่อตั้งปุ่มลัด

### โครงสร้างโปรเจกต์

```text
chess-engine-assistant/
├── browser_extension/              # ส่วนขยาย Chrome/Edge (MV3) สำหรับ Chess.com
│   ├── manifest.json               # ไฟล์ตั้งค่าส่วนขยาย (v1.9.0)
│   ├── content.js                  # ตัวเชื่อม WebSocket, วาดลูกศร, Quick Move, Auto-Play & Toast
│   ├── page_bridge.js              # ตัวอ่านกระดาน/FEN และตัวเดินหมาก (MAIN world)
│   ├── popup.html                  # หน้าตา Popup (4 ธีม, Auto-Play, Quick Slots)
│   ├── popup.js                    # ลอจิก Popup, ตัวควบคุม Auto-Play และ Top Engine Lines
│   ├── styles.css                  # สไตล์ Eval Bar, HUD Pill, ป้าย Auto-Play และ Toast
│   └── icons/                      # ไอคอนส่วนขยายและโปรแกรม (16/48/128px)
├── local_engine_server/            # โปรแกรมหลักและ WebSocket UCI Server
│   ├── server.py                   # GUI (Tkinter), ธีม, หน้าต่าง Keybinds & WS server
│   ├── engine_manager.py           # ตัวคุม UCI แบบ async, ConfigStore & path สำหรับ .exe
│   ├── hotkey_manager.py           # Windows GlobalHotkeyManager (RegisterHotKey ผ่าน ctypes)
│   ├── build_exe.py                # สคริปต์ PyInstaller สร้างไฟล์ .exe เดียวพร้อมไอคอน
│   ├── requirements.txt            # websockets>=12.0
│   ├── config.json                 # การตั้งค่าเอนจินและ Keybinds เฉพาะเครื่อง
│   ├── Start_Chess_Engine_Studio.bat
│   └── Start_Chess_Engine_Studio.vbs
├── build_exe.bat                   # สคริปต์คลิกเดียวสำหรับ build ChessEngineStudio.exe
├── Start_Chess_Engine_Studio.bat   # ตัวเปิดโปรแกรม (มีหน้าต่าง Terminal)
├── Start_Chess_Engine_Studio.vbs   # ตัวเปิดโปรแกรม (ไม่มีหน้าต่างดำ)
└── LICENSE                         # MIT License
```

[กลับขึ้นด้านบน](#top)
