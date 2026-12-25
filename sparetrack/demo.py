"""Fully fictional records. Never reads or copies the original company database."""
from .database import normalize

def seed_demo(db):
    records = [
        ("DEMO-001","Bearing","DemoWorks","Bearing 25 mm",20,5,30,180),
        ("DEMO-002","Sensor","Fictional Controls","Proximity sensor",3,5,20,850),
        ("DEMO-003","Filter","DemoWorks","Hydraulic filter",0,2,10,420),
        ("DEMO-004","Motor","Sample Motion","Motor coupling",12,2,8,1250),
        ("DEMO-005","Electrical","Fictional Controls","24 V relay",18,4,25,260),
        ("DEMO-006","Seal","Sample Motion","O-ring kit",40,10,60,95),
        ("DEMO-007","Pneumatic","DemoWorks","Air valve",8,2,15,760),
        ("DEMO-008","Electrical","Sample Motion","Fuse 5 A",15,3,25,35),
    ]
    with db.write() as conn:
        if conn.execute("SELECT 1 FROM metadata WHERE key='demo_initialized'").fetchone():
            return
        if conn.execute("SELECT 1 FROM spare_parts").fetchone() is None:
            for sku,category,brand,desc,stock,minimum,maximum,price in records:
                db._insert(conn, normalize(dict(item_no=sku,sub_component=category,brand=brand,descriptions=desc,
                    balance=stock,min_stock=minimum,max_stock=maximum,price_1_supplier_1=price,
                    machine_01=2,machine_02=1,note="Synthetic demo record")), "Demo seed")
            db._withdraw(conn, "DEMO-001", 2, "Demo operator", "Preventive maintenance", 180)
            db._withdraw(conn, "DEMO-005", 3, "Demo operator", "Demo repair", 260)
        conn.execute("INSERT INTO metadata VALUES('demo_initialized','true')")
