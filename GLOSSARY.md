# Manufacturing Tracking

ระบบติดตาม **Order** ที่เดินผ่านลำดับ **Step** ของการผลิต และติดตามการใช้ **Resource** ในแต่ละ **Step**

## Language

### โครงสร้างการผลิต

**Product**:
สินค้าที่ผลิตได้ แต่ละ **Product** ผูกกับ **Route** หนึ่งเส้น
_Avoid_: Item, SKU

**Route**:
ลำดับ **Step** ที่กำหนดไว้ตายตัวสำหรับผลิต **Product** หนึ่ง
_Avoid_: Workflow, pipeline, process

**Step**:
ขั้นตอนการทำงานหนึ่งขั้นใน **Route** ซึ่งกำหนด **Standard Consumption** และ **Capacity** ของตัวเอง
_Avoid_: Stage, station, phase

**Capacity**:
จำนวน **Order** สูงสุดที่ **Step** หนึ่งทำพร้อมกันได้ในสถานะ **In Progress**
_Avoid_: Slot, limit

### Order

**Order**:
คำสั่งผลิต **Product** จำนวนหนึ่ง (quantity) ซึ่งเคลื่อนผ่านทุก **Step** ใน **Route** ทั้งใบ ไม่แบ่งล็อต
_Avoid_: Job, work order, ticket

**Order Status**:
สถานะของ **Order** ทั้งใบ มีค่า Pending, In Production, On Hold, Completed หรือ Cancelled

**Release**:
การปล่อย **Order** ที่เป็น Pending เข้าไลน์ผลิต โดยเข้าไปเป็น **Queued** ที่ **Step** แรกของ **Route**
_Avoid_: Submit, launch

**Due Date**:
วันที่ **Order** ควรผลิตเสร็จ ถ้าเลยวันนี้ไปแล้วแต่ **Order** ยังไม่ Completed ถือว่า overdue

**On Hold**:
**Order** ที่ถูกพักไว้ขณะเป็น **Queued** และจะกลับไปเป็น **Queued** ที่ **Step** เดิมเมื่อ resume

**Step Status**:
สถานะของ **Order** ภายใน **Step** ปัจจุบัน มีค่า **Queued**, **In Progress** หรือ **Done**

**Queued**:
**Order** มาถึง **Step** แล้วแต่ยังไม่เริ่มงาน

**In Progress**:
**Order** กำลังถูกทำงานใน **Step** และกำลังใช้ **Resource**

**Done**:
**Order** ทำงานใน **Step** เสร็จแล้ว จากนั้นเดินไปเข้า **Queued** ของ **Step** ถัดไป หรือ **Order** เป็น Completed ถ้าเป็น **Step** สุดท้าย

**Order Event**:
บันทึกการเปลี่ยนสถานะของ **Order** หนึ่งครั้งพร้อมเวลา รวมกันเป็นประวัติที่ใช้ตรวจย้อนหลังได้
_Avoid_: Log, audit entry

### Resource

**Resource**:
สิ่งที่ **Step** ใช้ไปในการผลิต มี 3 ชนิด คือ **Material**, **Machine** และ **Labour**

**Material**:
**Resource** สิ้นเปลืองที่มีสต็อกและหมดไปเมื่อใช้ นับเป็นหน่วย เช่น kg หรือชิ้น
_Avoid_: Raw material, inventory item

**On Hand**:
ยอด **Material** ที่มีอยู่จริงในสต็อก ยอดนี้ลดลงเมื่อมี **Actual Consumption** เท่านั้น

**Reservation**:
ยอด **Material** ที่ถูกกันไว้ให้ **Order** ตอนเริ่ม **In Progress** ตามค่า **Standard Consumption** และจะถูกปล่อยคืนเมื่อ **Done** หรือเมื่อ **Order** ถูก Cancelled
_Avoid_: Allocation, hold

**Available**:
ยอด **On Hand** ลบด้วย **Reservation** ทั้งหมด เป็นยอดที่ **Order** ใหม่จองได้

**Machine**:
**Resource** ที่เป็นเวลาเครื่องจักร นับเป็นชั่วโมงเครื่อง

**Labour**:
**Resource** ที่เป็นเวลาแรงงาน นับเป็นชั่วโมงคน
_Avoid_: Worker, staff, manpower

**Standard Consumption**:
ปริมาณ **Resource** ที่ **Step** คาดว่าจะใช้ต่อ **Product** หนึ่งหน่วย
_Avoid_: BOM, planned usage

**Actual Consumption**:
ปริมาณ **Resource** ที่ใช้จริงเมื่อ **Order** จบ **Step** ซึ่งผู้ใช้ยืนยันหรือแก้จากค่าที่คำนวณจาก **Standard Consumption**
_Avoid_: Usage, consumed

**Variance**:
ส่วนต่างระหว่าง **Actual Consumption** กับ **Standard Consumption** × quantity ของ **Order**
