# คู่มือ SpareTrack v3.0.0-rc.1 Phase 4 (Windows)

## 1. เปิดโปรแกรมใน VS Code

1. แตก ZIP ลงในโฟลเดอร์ใหม่ ไม่แก้ทับ Phase 1/2/2.1/3
2. เปิด VS Code → File → Open Folder → เลือก **SpareTrack_Phase4 ชั้นใน** ที่มี main.py และ requirements.txt
3. เปิด Terminal → New Terminal แล้วรันทีละคำสั่ง (คุณมี Python 3.12.10 อยู่แล้ว)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m sparetrack.analytics_demo --directory local-demo-phase4-analytics
$env:SPARETRACK_DATA_DIR = "$PWD\local-demo-phase4-analytics"
.\.venv\Scripts\python.exe main.py
```

คำสั่งสร้าง demo ให้รันครั้งแรกเท่านั้น (ไม่เขียนทับ directory ที่มีแล้ว) ครั้งต่อไปตั้ง SPARETRACK_DATA_DIR และเปิด main.py ได้เลย หาก Terminal อยู่โฟลเดอร์ชั้นนอก ให้ cd SpareTrack_Phase4 ก่อนติดตั้ง requirements.

สำคัญ: Phase 4 ใช้ AppData v3 ร่วมกับ Phase 3 หากไม่ได้ตั้ง SPARETRACK_DATA_DIR จึงควรตั้งตัวแปรนี้ทุกครั้งเพื่อใช้ demo แยกและไม่แตะข้อมูลเดิม.

ชุด Analytics demo มีข้อมูลจำลอง 8 SKU และประวัติการรับ/เบิก 6 เดือนเต็มย้อนหลัง เพื่อทดลอง Forecast และ ABC. หากต้องการชุดเล็ก มี 8 SKU และ 2 ธุรกรรม ให้ใช้ตัวแปร SPARETRACK_DATA_DIR ชี้ไปยังโฟลเดอร์ใหม่โดยไม่ต้องเรียกตัวสร้าง Analytics demo.

## 2. ทดลองฟังก์ชัน

- Dashboard, Inventory, Withdrawal, Stock control ยังคงเดิม; ปรับ Text size 85–150% ได้
- Stock in: เลือก DEMO-002, จำนวน 8, ราคา 850, Operator และ Reason, Supplier/Reference ตามต้องการ; ดู Preview 3 → 11 ก่อนกด Receive stock แล้วเช็ก Inventory, Stock control และ Movement ledger. ยอดเกิน Max มีคำเตือน แต่รับเข้าได้ตามจริง. ราคาที่รับเข้าเก็บใน ledger ไม่เปลี่ยนราคา supplier อัตโนมัติ
- Movement ledger: ดู Opening, Stock in, Withdrawal, Adjustment กรองตามประเภท; คอลัมน์ Change เป็นจำนวนบวก/ลบ พร้อมยอดก่อน/หลัง, ราคา, ผู้ทำรายการ, เหตุผล, Supplier และ Reference. การแก้ยอดจาก Inventory หรือ Excel import บันทึก Adjustment
- Analytics: ดู ABC, มูลค่าการเบิกย้อนหลัง 365 วัน, กราฟจำนวนเบิกรายเดือนที่มีข้อมูล, Forecast, Reorder point และ Suggest qty. ปรับ Lead time 1–365 วัน แล้วกด Calculate
- Data tools: Create backup → แสดงไฟล์สำรอง จากนั้น Restore copy → เลือกไฟล์สำรอง → แสดงโฟลเดอร์ใหม่ ข้อมูลที่กำลังใช้อยู่ไม่ถูกเขียนทับ หากต้องการดูสำเนา ให้ปิดแอปแล้วตั้ง SPARETRACK_DATA_DIR เป็นโฟลเดอร์ที่แสดงและเปิดโปรแกรมใหม่

## 3. วิธีคำนวณ Analytics

ABC จัดอันดับ SKU ตามมูลค่าการเบิกจริง 365 วันล่าสุด ใช้ราคาที่ snapshot ไว้ในธุรกรรม: A สัดส่วนสะสม 80% แรก, B 15% ถัดมา, C ส่วนท้าย (รายการที่พาดผ่านขอบแบ่งยังอยู่กลุ่มก่อนขอบ) รายการมูลค่า 0 เป็น N/A.

Forecast ใช้ค่าเฉลี่ยจำนวนเบิก 3 เดือนปฏิทินเต็มล่าสุด ต้องมีรายการเบิกของ SKU ก่อนช่วง 3 เดือนและอย่างน้อย 2 เดือนมีการเบิกจริง หากไม่พอแสดง N/A. เดือนที่ไม่มีรายการในช่วงที่มีประวัติถือเป็น 0 ที่บันทึกไว้ ไม่ได้แปลว่าไม่มีความต้องการจริง. ไม่ใช่ ML และไม่ได้วัดความแม่นยำจากข้อมูลจริง.

Reorder point = Min + ปัดขึ้น (Forecast × Lead time / 30). ถ้าไม่มี Forecast ใช้ Min. เมื่อ Balance ≤ Reorder point แนะนำให้เติมถึง Max หากกำหนดไว้; หากไม่มี Max ใช้ Reorder point + ปัดขึ้น Forecast (ถ้าไม่มี Forecast ใช้ Min). ไม่แนะนำเกิน Max และแจ้ง Review ถ้า Reorder point สูงกว่า Max. ใช้ประกอบการตัดสินใจเท่านั้น ไม่สั่งซื้ออัตโนมัติ ไม่รวมของที่กำลังสั่งซื้อ คำสั่งจอง และความแปรปรวนจริง.

## 4. ใช้ฐานข้อมูล Phase 2 เดิม (เฉพาะ demo ที่คุณมีสิทธิ์)

Phase 4 ใช้ schema เดิมของ Phase 3 และ AppData v3 แยกจาก v2 ไม่จำเป็นต้องย้ายข้อมูล หากต้องการย้าย ให้ปิด Phase 2 แล้วใช้คำสั่งคัดลอกโดยแก้เส้นทางต้นทาง:

```powershell
.\.venv\Scripts\python.exe -m sparetrack.migrate_copy "C:\path\to\phase2\sparetrack_demo.db" --directory "$PWD\migrated-demo"
$env:SPARETRACK_DATA_DIR = "$PWD\migrated-demo"
.\.venv\Scripts\python.exe main.py
```

ต้นฉบับเปิดแบบอ่านอย่างเดียว สำเนาเท่านั้นที่อัปเกรด Ledger เริ่มจากยอดคงเหลือขณะย้าย ไม่สร้างประวัติย้อนหลังขึ้นเอง ใบเบิกเดิมยังอยู่ใน Withdrawal และ Analytics. รูปภาพ/ตั้งค่าไม่ได้ถูกย้ายด้วย. ห้ามนำฐานข้อมูลจริงบริษัทมาใส่ใน demo หรือชี้แอป Phase 3 ไปยังไฟล์ต้นฉบับเพราะอาจอัปเกรดไฟล์นั้นโดยตรง.

## 5. ทดสอบ

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\smoke_ui.py
```

ผ่านใน Linux 47 tests และ GUI smoke 7 เมนู 4 ขนาดหน้าต่าง. Phase 3 ผ่าน Windows 46 tests และ GUI smoke แล้วตาม log ที่ผู้ใช้ส่งมา แต่ Phase 4 ต้องรันซ้ำบน Windows. ข้อความ ValidationError/IntegrityError จากกรณีทดลองผิดพลาดเป็นสิ่งที่คาดไว้ หากท้ายสุดแสดง OK. ทดสอบเพิ่มด้วยตนเองเรื่องรูปภาพ, PDF ภาษาไทย, Excel, ตารางเลื่อน, Restore และ EXE.

## 6. สร้าง Windows EXE

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

หลัง build สำเร็จจะได้ dist\SpareTrack.exe, self-test JSON และ SHA256SUMS.txt (ตรวจสอบไฟล์). สคริปต์จะทดสอบ EXE ด้วยฐานข้อมูลสมมติชั่วคราวโดยไม่แตะข้อมูลเดิม. ยังไม่ได้ build จริงในสภาพแวดล้อม Linux. EXE เปิดฐานข้อมูลใน AppData v3 ตามปกติ หรือใช้ SPARETRACK_DATA_DIR จาก Terminal ที่เรียก EXE.

## 7. เตรียม GitHub

README อังกฤษ, changelog, tests, CI และภาพหน้าจอจำลองอยู่ในโปรเจกต์แล้ว. ต้องขออนุญาตบริษัทก่อนเผยแพร่โค้ดที่ดัดแปลงจากงานฝึกงาน. ตั้ง repository เป็น Private ก่อน. ตรวจ git status/ไฟล์ staged ทุกครั้ง; ห้ามนำข้อมูลจริง, database, รูปจริง, รายงาน, credentials, venv หรือ EXE เดิมลง GitHub. ไฟล์ตัวอย่างใน data เป็นข้อมูลสมมติ. ใช้ GitHub Release สำหรับ EXE หลังได้รับอนุญาตและทดสอบ Windows แล้ว.

## 8. ข้อจำกัด

แอป single-user local SQLite ยังไม่มี login/roles หรือ cloud sync. Backup/Restore ครอบคลุม SQLite เท่านั้น ไม่รวมรูปภาพ, ตั้งค่า, Excel/PDF. Forecast เป็น baseline ไม่รับประกันความแม่นยำ. Matplotlib เปลี่ยนไปใช้ fixed margins เพื่อแก้ warning จากการย่อหน้าต่าง แต่ยังต้องตรวจบน Windows. หน้าจอเล็กและฟอนต์ใหญ่ต้องเลื่อน. ผลทดสอบใน test-results.txt.

## 9. เอกสาร Release และสมัครงาน

- [Release checklist + ขั้นตอน GitHub](docs/RELEASE_CHECKLIST.md)
- [ข้อความ CV ภาษาอังกฤษ](docs/PORTFOLIO.md)
- [คำถามสัมภาษณ์](docs/INTERVIEW.md)
- [Demo script](docs/DEMO_SCRIPT.md) และ [วิดีโอแบบไม่มีเสียงจากภาพหน้าจอจริง Phase 3](docs/SpareTrack_demo_walkthrough.mp4)
- [Architecture](docs/diagrams/architecture.png) และ [ERD](docs/diagrams/erd.png)
