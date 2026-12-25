"""Create a separate fictional 6-month dataset. Refuses existing directories."""
import argparse
from datetime import timedelta
from pathlib import Path
import pandas as pd
from .database import DatabaseManager, normalize

def create_analytics_demo(folder,now=None):
    folder=Path(folder).resolve()
    folder.mkdir(parents=True,exist_ok=False)
    db=DatabaseManager(folder/"sparetrack_demo.db")
    month=pd.Timestamp(now or pd.Timestamp.now()).to_period("M")
    opening=str((month-6).start_time)
    parts=[
        ("DEMO-001","Bearing","Bearing 25 mm",18,5,30,180),
        ("DEMO-002","Sensor","Proximity sensor",3,5,20,850),
        ("DEMO-003","Filter","Hydraulic filter",0,2,10,420),
        ("DEMO-004","Motor","Motor coupling",12,2,8,1250),
        ("DEMO-005","Electrical","24 V relay",15,4,25,260),
        ("DEMO-006","Seal","O-ring kit",40,10,60,95),
        ("DEMO-007","Pneumatic","Air valve",8,2,15,760),
        ("DEMO-008","Electrical","Fuse 5 A",15,3,25,35)]
    with db.write() as conn:
        for sku,category,desc,balance,minimum,maximum,price in parts:
            db._insert(conn,normalize(dict(item_no=sku,sub_component=category,brand="Fictional Supply",descriptions=desc,
                                          balance=balance,min_stock=minimum,max_stock=maximum,price_1_supplier_1=price,note="Synthetic analytics demo")), "Demo seed")
        conn.execute("UPDATE stock_movements SET occurred_at=?",(opening,))
        conn.execute("UPDATE history SET date=?,time=?",(opening[:10],opening[11:19]))
        for m in range(6,0,-1):
            date=(month-m).start_time
            for i,(sku,_,_,_,_,_,price) in enumerate(parts):
                qty=1+(i*3+m*2)%7
                if i==7 and m%2:continue  # intermittent demand
                receipt=(date+timedelta(days=3,hours=9)).strftime("%Y-%m-%d %H:%M:%S")
                issue=(date+timedelta(days=12,hours=10)).strftime("%Y-%m-%d %H:%M:%S")
                db._receive(conn,sku,qty,"Demo seed","Synthetic replenishment",price,"Fictional Supply",f"DEMO-{m}-{i}",receipt)
                conn.execute("UPDATE history SET date=?,time=? WHERE id=last_insert_rowid()",(receipt[:10],receipt[11:]))
                db._withdraw(conn,sku,qty,"Demo seed","Synthetic maintenance",price,issue)
                conn.execute("UPDATE history SET date=?,time=? WHERE id=last_insert_rowid()",(issue[:10],issue[11:]))
        conn.execute("UPDATE transactions SET status='Closed'")
        conn.execute("INSERT INTO metadata VALUES('demo_initialized','true')")
        conn.execute("INSERT INTO metadata VALUES('analytics_demo','fictional six months')")
    return folder

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory",default="local-demo-phase3-analytics")
    args=parser.parse_args()
    try:
        folder=create_analytics_demo(args.directory)
        print(f"Fictional analytics demo created: {folder}")
    except FileExistsError:
        parser.exit(1,"Directory already exists. Choose a new --directory; no files were overwritten.\n")
