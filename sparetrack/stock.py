"""Version 3 stock ledger schema and append operation."""
from datetime import datetime

def create_ledger(conn):
    conn.execute("""CREATE TABLE stock_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        part_id INTEGER REFERENCES spare_parts(id) ON DELETE SET NULL,
        item_no TEXT NOT NULL, description TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('Opening','Stock in','Withdrawal','Adjustment')),
        delta INTEGER NOT NULL CHECK(typeof(delta)='integer'),
        before_qty INTEGER NOT NULL CHECK(before_qty>=0),
        after_qty INTEGER NOT NULL CHECK(after_qty>=0 AND after_qty=before_qty+delta),
        unit_cost REAL CHECK(unit_cost IS NULL OR unit_cost>=0),
        operator TEXT NOT NULL, reason TEXT NOT NULL, supplier TEXT NOT NULL DEFAULT '',
        reference TEXT NOT NULL DEFAULT '', occurred_at TEXT NOT NULL,
        CHECK((kind='Stock in' AND delta>0) OR (kind='Withdrawal' AND delta<0)
              OR (kind='Opening' AND before_qty=0 AND delta>=0) OR (kind='Adjustment' AND delta<>0))
    )""")
    conn.execute("CREATE INDEX movement_date_idx ON stock_movements(occurred_at)")

def append_movement(conn,row,kind,before,after,operator,reason,unit_cost=None,supplier="",reference="",occurred_at=None):
    now=occurred_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur=conn.execute("""INSERT INTO stock_movements(part_id,item_no,description,kind,delta,before_qty,after_qty,
        unit_cost,operator,reason,supplier,reference,occurred_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (row["id"],row["item_no"],row["descriptions"],kind,after-before,before,after,unit_cost,operator,reason,supplier,reference,now))
    return cur.lastrowid
