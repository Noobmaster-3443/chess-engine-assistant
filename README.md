# Chess Engine Studio & Chess.com Overlay (v1.7.0)

## วิธีเปิดใช้งานแบบคลิกเดียว (ไม่ต้องเปิด Terminal)
1. ดับเบิลคลิกไฟล์ **`Start_Chess_Engine_Studio.vbs`** (หน้าต่างโปรแกรมจะเปิดขึ้นทันทีโดยไม่มีหน้าต่างดำ)
2. กดปุ่ม **`🖥 สร้างไอคอนหน้าจอ`** มุมขวาบนของโปรแกรม เพื่อวางทางลัดไว้บน Desktop สำหรับเปิดใช้งานครั้งต่อไปในคลิกเดียว

## การตั้งค่าเอนจินและ Personality
- กดปุ่ม **`+`** ด้านบนซ้ายเพื่อเลือกไฟล์เอนจิน (`.exe`) เช่น **Stockfish**, **Maia (Lc0)**, **RubiChess**, **Rodent NNUE**
- ด้านขวามือจะดึงตัวเลือกทั้งหมดของเอนจินนั้นมาแสดงอัตโนมัติ:
  - **General settings:** แก้ชื่อ, เวอร์ชัน, และค่า ELO
  - **Search settings:** เลือกรูปแบบการคิดได้ทั้ง **Depth**, **Time (วินาที)**, หรือ **Nodes** (เช่นตั้ง `Nodes = 3` สำหรับ Rodent / Maia)
  - **Advanced settings:** ปรับค่า `Hash`, `Threads`, `MultiPV`, `UCI_LimitStrength`, `UCI_Elo`, `PersonalityFile`, `WeightsFile`, `NNUE`, `Taunting`, `UseBook` ฯลฯ ได้ครบทุกตัวเลือก
