<a id="top"></a>

# Chess Engine Studio & Chess.com Overlay (v1.7.0)

**[English](#en)** | **[ภาษาไทย](#th)**

---

<a id="en"></a>

## English

A local UCI chess engine manager (**Chess Engine Studio**) paired with a browser extension to analyze positions, display a real-time evaluation bar, and draw best-move arrows directly on **Chess.com**.

### Prerequisites

* **Python 3** installed on your system (make sure `Add Python to PATH` is checked during installation).
* **UCI Chess Engine binaries (`.exe`)** such as Stockfish, Maia (Lc0), RubiChess, or Rodent NNUE.
* **Web Browser:** Google Chrome or Microsoft Edge.

### Step 1: Download & Setup

1. Download the latest `.zip` archive from the **Releases** page on the right and extract it to your computer.
2. Open the `local_engine_server` folder, right-click inside an empty space, and select **Open in Terminal** (or navigate to this folder in Command Prompt).
3. Run the following command to install the required dependency (first time only): `pip install -r requirements.txt`

### Step 2: Install the Browser Extension

1. Open Google Chrome and go to `chrome://extensions` (or `edge://extensions` for Microsoft Edge).
2. Enable **Developer mode** in the top-right corner.
3. Click **Load unpacked** and select the `browser_extension` folder inside the project directory.

### One-Click Launch (No Terminal Required)

1. Double-click `Start_Chess_Engine_Studio.vbs` to launch the application window directly without a console window.
2. Click the `🖥 สร้างไอคอนหน้าจอ` (Create Desktop Shortcut) button in the top-right corner of the app to place a shortcut on your Desktop for future one-click access.

### Engine & Personality Configuration

* Click the `+` button in the top-left panel to add UCI engine executables (`.exe`) such as Stockfish, Maia (Lc0), RubiChess, or Rodent NNUE.
* The right-hand inspector automatically loads all UCI options supported by the selected engine:
  * **General settings:** Edit the display name, version, and ELO rating.
  * **Search settings:** Choose between Depth, Time (seconds), or Nodes (e.g., `Nodes = 3` for Rodent / Maia).
  * **Advanced settings:** Configure `Hash`, `Threads`, `MultiPV`, `UCI_LimitStrength`, `UCI_Elo`, `PersonalityFile`, `WeightsFile`, `NNUE`, `Taunting`, `UseBook`, and other engine-specific options.

### Using on Chess.com

1. Keep **Chess Engine Studio** running and make sure your preferred engine is active.
2. Open a game or analysis board on **Chess.com**.
3. The connection badge in the app will turn green, and the evaluation bar with best-move arrows will appear on the board automatically. Click the extension icon in your browser toolbar anytime to switch engines or adjust search depth.

[Back to Top](#top)

---

<a id="th"></a>

## ภาษาไทย

โปรแกรมจัดการเอนจินหมากรุกส่วนตัวบนเครื่อง (Local UCI Engine Manager) ที่เชื่อมต่อกับส่วนขยายเบราว์เซอร์เพื่อวิเคราะห์กระดาน แสดงแถบวัดความได้เปรียบ (Eval Bar) และวาดลูกศรแนะนำตาเดินแบบเรียลไทม์บน **Chess.com**

### สิ่งที่ต้องเตรียมก่อนติดตั้ง

* **Python 3** ติดตั้งไว้ในเครื่อง (ระหว่างติดตั้งให้ติ๊กเลือกช่อง `Add Python to PATH` ด้วย)
* **ไฟล์เอนจินหมากรุก (`.exe`)** เช่น Stockfish, Maia (Lc0), RubiChess หรือ Rodent NNUE
* **เบราว์เซอร์** Google Chrome หรือ Microsoft Edge

### ขั้นตอนที่ 1: ดาวน์โหลดและเตรียมโปรแกรม

1. ดาวน์โหลดไฟล์ `.zip` เวอร์ชันล่าสุดจากหน้า **Releases** ทางด้านขวามือ แล้วแตกไฟล์ไว้ในเครื่อง
2. เปิดโฟลเดอร์ `local_engine_server` คลิกขวาในพื้นที่ว่างแล้วเลือก **Open in Terminal** (หรือเปิด Command Prompt แล้วเข้าไปที่โฟลเดอร์นี้)
3. พิมพ์คำสั่งนี้เพื่อติดตั้งไลบรารีที่จำเป็น (ทำเพียงครั้งแรกครั้งเดียว): `pip install -r requirements.txt`

### ขั้นตอนที่ 2: ติดตั้งส่วนขยายเบราว์เซอร์ (Browser Extension)

1. เปิด Google Chrome แล้วพิมพ์ `chrome://extensions` ในช่อง URL (หรือ `edge://extensions` สำหรับ Edge)
2. เปิดสวิตช์ **Developer mode** ที่มุมขวาบน
3. กดปุ่ม **Load unpacked** แล้วเลือกโฟลเดอร์ `browser_extension` ที่อยู่ในโปรเจกต์

### วิธีเปิดใช้งานแบบคลิกเดียว (ไม่ต้องเปิด Terminal)

1. ดับเบิลคลิกไฟล์ `Start_Chess_Engine_Studio.vbs` (หน้าต่างโปรแกรมจะเปิดขึ้นทันทีโดยไม่มีหน้าต่างดำ)
2. กดปุ่ม `🖥 สร้างไอคอนหน้าจอ` มุมขวาบนของโปรแกรม เพื่อวางทางลัดไว้บน Desktop สำหรับเปิดใช้งานครั้งต่อไปในคลิกเดียว

### การตั้งค่าเอนจินและ Personality

* กดปุ่ม `+` ด้านบนซ้ายเพื่อเลือกไฟล์เอนจิน (`.exe`) เช่น Stockfish, Maia (Lc0), RubiChess, Rodent NNUE
* ด้านขวามือจะดึงตัวเลือกทั้งหมดของเอนจินนั้นมาแสดงอัตโนมัติ:
  * **General settings:** แก้ชื่อ, เวอร์ชัน, และค่า ELO
  * **Search settings:** เลือกรูปแบบการคิดได้ทั้ง Depth, Time (วินาที), หรือ Nodes (เช่นตั้ง `Nodes = 3` สำหรับ Rodent / Maia)
  * **Advanced settings:** ปรับค่า `Hash`, `Threads`, `MultiPV`, `UCI_LimitStrength`, `UCI_Elo`, `PersonalityFile`, `WeightsFile`, `NNUE`, `Taunting`, `UseBook` ฯลฯ ได้ครบทุกตัวเลือก

### การใช้งานบน Chess.com

1. เปิดโปรแกรม Chess Engine Studio ทิ้งไว้และเลือกเอนจินที่ต้องการใช้งาน
2. เข้าหน้ากระดานเล่นหรือวิเคราะห์เกมบน **Chess.com**
3. สถานะในโปรแกรมจะเปลี่ยนเป็นเชื่อมต่อแล้ว และบนกระดานจะแสดงแถบคะแนนความได้เปรียบพร้อมลูกศรแนะนำตาเดินอัตโนมัติ (สามารถกดที่ไอคอน Extension บนแถบเบราว์เซอร์เพื่อเปลี่ยนเอนจินหรือปรับความลึกได้ทันที)

[กลับขึ้นด้านบน](#top)
