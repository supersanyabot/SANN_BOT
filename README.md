# SANN_BOT (Onmyoji Automation Suite)

[![Windows 11 Compatible](https://img.shields.io/badge/Windows%2011-Compatible-0078D4?logo=windows11&logoColor=white)](#)
[![Python 3.14+](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)](#)
[![OpenCV Ready](https://img.shields.io/badge/OpenCV-5.0+-5C3EE8?logo=opencv&logoColor=white)](#)
[![Theme](https://img.shields.io/badge/Theme-Dark%20Modern-202020)](#)

**SANN_BOT** คือระบบบอทช่วยเล่นเกม 陰陽師 (Onmyoji) บน Steam เวอร์ชันปรับปรุงใหม่ พร้อม UI แบบ **Dark Modern (Windows 11 Native Theme)** และ Core Engine อัปเกรดความเสถียร รองรับการตรวจจับระดับ Sub-pixel พร้อมพิกัด `(x, y)`

---

## 🌟 จุดเด่นและฟีเจอร์เวอร์ชัน SANN_BOT (v2.0.0)

1. **🎨 Windows 11 Dark Modern Theme**:
   - ปรับ Title bar ให้เป็น Immersive Dark Mode อัตโนมัติด้วย DWM API
   - ดีไซน์ขอบโค้งมนสไตล์ Windows 11 Fluent Design
   - โทนสีมืดสบายตา (`#202020` / `#2A2A2A`) ไม่สะท้อนแสงขณะฟาร์มข้ามคืน

2. **⚔️ Explore Mode อัจฉริยะ (Chapter 28 Hard Preferred)**:
   - ตรวจสอบและลง Chapter 28 แบบ Hard Mode เสมอ
   - ระบบ **State Recovery**: บอทสามารถเริ่มทำงานได้จากทุกสถานะ (แม้บอสตายไปแล้วและมี "เป๋าปลิว" ลอยอยู่)
   - ปรับปรุงการหาบอสด้วยเทมเพลต `fightBoss.png` ความแม่นยำ 99.5%+ หมดปัญหาจำสับสนกับมอนสเตอร์ธรรมดา
   - ตรวจรับ/ปฏิเสธ Co-op Wanted Quest ตลอดเวลาแบบไม่ให้บอทค้าง

3. **🏰 Realm Raid (3W3L & เคลียร์กระดาน)**:
   - รองรับโหมดฟาร์ม **ชนะ 3 / แพ้ 3 (Win 3 Fail 3)** เพื่อคุมแต้มและวนตั๋วอัตโนมัติ
   - ระบบกดรับกล่องรางวัล 3 เขต และสลับไปกดยอมแพ้ทันทีที่เข้าสนาม
   - แก้ไขปัญหาปุ่ม **Attack** ค้าง โดยปรับให้คลิกปุ่ม Attack แบบ Standalone ทันทีที่ปรากฏบนจอ
   - ระบบนับจำนวนแบบ **NMS (Non-Maximum Suppression)** รองรับ Python 3.14 และ OpenCV 5.0

4. **📍 Real-time Coordinate Logging**:
   - ทุกครั้งที่ตรวจจับรูปภาพ ระบบจะบันทึกพิกัดจริง `pos: [x, y]` และ Confidence Score ลง Log เพื่อให้ตรวจสอบและนำไปต่อยอดได้ง่าย

---

## 🚀 วิธีการใช้งาน

### 1. ใช้งานผ่านตัวโปรแกรมสำเร็จรูป (Standalone Release)
1. ดาวน์โหลดโฟลเดอร์ `SANN_BOT_Release`
2. ปรับขนาดหน้าจอเกม Onmyoji เป็น `1136x640` (หรือตั้งค่า Display Scale ใน Windows เป็น 100%)
3. เปิดไฟล์ `SANN_BOT.exe`
4. เลือกโหมดที่ต้องการ (เช่น Explore, Realm Raid, หรือ RealmRaidW3F3) แล้วกด **Start**

### 2. รันตรงผ่าน Source Code (CLI / Python)
```bash
# ติดตั้งไลบรารีที่จำเป็น
pip install opencv-python numpy pyautogui pywin32 pillow

# ตัวอย่างการรัน Realm Raid Win3Fail3 6 รอบ
python runprocess.py RealmRaidW3F3 GB <Game_HWND> 0 6 AllRaid None None None None None None
```

---

## 🛠️ โครงสร้างโปรเจกต์
- `GameMode/` : โมดูลตรรกะของแต่ละโหมดเกม (SingleExplore, RealmRaid, RealmRaidW3F3, Soul, ฯลฯ)
- `Module/` : ระบบประมวลผลภาพ `GameControl.py`, Logging, Config Loader, และ Game Utils
- `Image/` : ชุดรูปภาพ Template อ้างอิงความแม่นยำสูง
- `UI/` : Source code โปรแกรม C# WinForms สำหรับส่วนติดต่อผู้ใช้ (`SANN_BOT.exe`)

---

## 📄 License & Credits
พัฒนาและปรับแต่งโดย **SANN** (`supersanyabot`)
อ้างอิงและพัฒนาต่อยอดจากโครงสร้างเดิมของ NSBot เพื่อความเสถียรและความสวยงามสูงสุดบน Windows 11
