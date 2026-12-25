"""SQLite repository. Stock and issue history share a single write transaction."""
from contextlib import contextmanager, closing
from datetime import datetime
from pathlib import Path
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import logging
import re
import sqlite3
from uuid import uuid4
import pandas as pd

from .config import app_dir
from .stock import create_ledger, append_movement

MACHINES = [f"machine_{i:02}" for i in range(1, 17)]
COUNTS = MACHINES + ["total_usage", "has_spare", "min_stock", "max_stock", "balance"]
PRICES = [f"price_{grade}_supplier_{i}" for grade in (1, 2) for i in range(1, 5)] + [f"repair_supplier_{i}" for i in range(1, 5)]
TEXT = ["item_no", "sub_component", "brand", "descriptions", "note"]
FIELDS = TEXT + COUNTS + PRICES
log = logging.getLogger(__name__)

class ValidationError(ValueError):
    pass

def clean_text(value):
    return "" if value is None or pd.isna(value) else str(value).strip()

def numeric(value, integer=False):
    value = clean_text(value).replace(",", "")
    try:
        number = Decimal(value if value not in ("", "-") else "0")
        if not number.is_finite() or number < 0 or number > 10**9:
            raise ValueError
        if integer:
            if number != number.to_integral_value():
                raise ValueError
            return int(number)
        return float(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        raise ValidationError("Invalid non-negative number: " + value) from None

def normalize(data):
    result = {k: clean_text(data.get(k)) for k in TEXT}
    result["item_no"] = result["item_no"].upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_.-]{0,63}", result["item_no"]):
        raise ValidationError("SKU must be 1–64 letters, digits, dots, underscores or hyphens.")
    if not result["descriptions"]:
        raise ValidationError("Description is required.")
    for k in COUNTS + PRICES:
        try:
            result[k] = numeric(data.get(k), k in COUNTS)
        except ValidationError as e:
            raise ValidationError(f"{k}: {e}") from None
    result["total_usage"] = sum(result[k] for k in MACHINES)
    if result["max_stock"] and result["max_stock"] < result["min_stock"]:
        raise ValidationError("Max stock must be >= min stock (or 0 for no limit).")
    return result

def inventory_value(df):
    return float((df["balance"] * df["price_1_supplier_1"]).sum()) if not df.empty else 0.0

class DatabaseManager:
    def __init__(self, db_path=None):
        self.db_path = Path(db_path or app_dir() / "sparetrack_demo.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.last_error = ""
        self.init_database()

    def _connection(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def write(self):
        with closing(self._connection()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    def read(self, sql, params=()):
        with closing(self._connection()) as conn:
            return pd.read_sql_query(sql, conn, params=params)

    def init_database(self):
        with self.write() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            existing = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='spare_parts'").fetchone()
            if (existing and version not in (2,3)) or (not existing and version != 0):
                raise ValidationError("Unsupported database. Use a separate SpareTrack demo database.")
            if version in (2,3):
                tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                required={"spare_parts","history","transactions","metadata","order_status"}
                if not required.issubset(tables) or (version==3 and "stock_movements" not in tables):
                    raise ValidationError("Incomplete SpareTrack database.")
                fields={r[1] for r in conn.execute("PRAGMA table_info(spare_parts)")}
                if not set(FIELDS+["id","created_by","created_date","created_time"]).issubset(fields):
                    raise ValidationError("Incompatible inventory schema.")
                if version==2:
                    # Upgrade an explicitly chosen copy. Ledger starts with current stock, not fabricated historic movements.
                    create_ledger(conn)
                    for row in conn.execute("SELECT * FROM spare_parts").fetchall():
                        append_movement(conn,row,"Opening",0,row["balance"],"Migration","Phase 2 opening balance")
                    conn.execute("PRAGMA user_version=3")
                return
            counts = ", ".join(f"{k} INTEGER NOT NULL DEFAULT 0 CHECK(typeof({k})='integer' AND {k}>=0)" for k in COUNTS)
            prices = ", ".join(f"{k} REAL NOT NULL DEFAULT 0 CHECK({k}>=0 AND {k}<=1000000000)" for k in PRICES)
            conn.execute(f"""CREATE TABLE spare_parts (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              item_no TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK(length(trim(item_no))>0),
              sub_component TEXT NOT NULL DEFAULT '', brand TEXT NOT NULL DEFAULT '',
              descriptions TEXT NOT NULL CHECK(length(trim(descriptions))>0), note TEXT NOT NULL DEFAULT '',
              {counts}, {prices}, created_by TEXT NOT NULL,
              created_date TEXT NOT NULL, created_time TEXT NOT NULL,
              CHECK(max_stock=0 OR max_stock>=min_stock))""")
            conn.execute("""CREATE TABLE history (
              id INTEGER PRIMARY KEY AUTOINCREMENT, part_id INTEGER REFERENCES spare_parts(id) ON DELETE SET NULL,
              item_no TEXT, sub_component TEXT, action TEXT, operator TEXT, date TEXT, time TEXT, detail TEXT)""")
            conn.execute("""CREATE TABLE transactions (
              id INTEGER PRIMARY KEY AUTOINCREMENT, part_id INTEGER NOT NULL REFERENCES spare_parts(id) ON DELETE RESTRICT,
              item_no TEXT NOT NULL, sub_component TEXT, brand TEXT, descriptions TEXT,
              quantity INTEGER NOT NULL CHECK(typeof(quantity)='integer' AND quantity>0),
              withdraw_date TEXT NOT NULL, withdraw_by TEXT NOT NULL, reason TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('Active','Closed')),
              price REAL NOT NULL CHECK(price>=0), total_price REAL NOT NULL CHECK(total_price>=0),
              balance_after INTEGER NOT NULL CHECK(balance_after>=0))""")
            conn.execute("""CREATE TABLE order_status (
              part_id INTEGER PRIMARY KEY REFERENCES spare_parts(id) ON DELETE CASCADE,
              status TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            conn.execute("CREATE INDEX tx_date_idx ON transactions(withdraw_date)")
            conn.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT)")
            create_ledger(conn)
            conn.execute("PRAGMA user_version=3")

    def _failure(self, exc):
        self.last_error = str(exc)
        log.warning("Database operation failed: %s", type(exc).__name__)
        return False

    @staticmethod
    def _part(conn, sku):
        return conn.execute("SELECT * FROM spare_parts WHERE item_no=? COLLATE NOCASE", (str(sku),)).fetchone()

    @staticmethod
    def _audit(conn, row, action, operator, detail):
        now = datetime.now()
        conn.execute("""INSERT INTO history(part_id,item_no,sub_component,action,operator,date,time,detail)
                        VALUES(?,?,?,?,?,?,?,?)""",
                     (row["id"] if row else None, row["item_no"] if row else "",
                      row["sub_component"] if row else "", action, operator,
                      now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), detail))

    def _insert(self, conn, data, operator):
        now = datetime.now()
        columns = FIELDS + ["created_by", "created_date", "created_time"]
        values = [data[k] for k in FIELDS] + [operator, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")]
        cur = conn.execute(f"INSERT INTO spare_parts ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", values)
        row = conn.execute("SELECT * FROM spare_parts WHERE id=?", (cur.lastrowid,)).fetchone()
        self._audit(conn, row, "Created", operator, "Initial balance: " + str(data["balance"]))
        append_movement(conn,row,"Opening",0,data["balance"],operator,"Initial balance")
        return row["id"]

    def _update(self, conn, row, data, operator):
        if data["item_no"] != row["item_no"]:
            raise ValidationError("SKU is immutable. Create a new SKU for a different part.")
        conn.execute(f"UPDATE spare_parts SET {','.join(k+'=?' for k in FIELDS)} WHERE id=?",
                     [data[k] for k in FIELDS] + [row["id"]])
        self._audit(conn, row, "Updated", operator, f"Balance: {row['balance']} -> {data['balance']}")
        if row["balance"] != data["balance"]:
            append_movement(conn,row,"Adjustment",row["balance"],data["balance"],operator,"Inventory edit / Excel import")

    def get_all_parts(self):
        return self.read("SELECT * FROM spare_parts ORDER BY id")

    def get_part_by_item(self, item_no):
        with closing(self._connection()) as conn:
            row = self._part(conn, item_no)
            return dict(row) if row else None

    def add_part(self, data):
        try:
            with self.write() as conn:
                self._insert(conn, normalize(data), clean_text(data.get("created_by")) or "Demo operator")
            return True
        except (ValidationError, sqlite3.Error) as e:
            return self._failure(e)

    def update_part(self, item_no, data, expected_balance=None):
        try:
            with self.write() as conn:
                row = self._part(conn, item_no)
                if row is None:
                    raise ValidationError("Part does not exist.")
                if expected_balance is not None and row["balance"] != expected_balance:
                    raise ValidationError("Balance changed. Reload the part before editing.")
                self._update(conn, row, normalize({**dict(row), **data}), clean_text(data.get("created_by")) or "Demo operator")
            return True
        except (ValidationError, sqlite3.Error) as e:
            return self._failure(e)

    def delete_part(self, item_no):
        try:
            with self.write() as conn:
                row = self._part(conn, item_no)
                if row is None:
                    raise ValidationError("Part does not exist.")
                if row["balance"] or conn.execute("SELECT 1 FROM transactions WHERE part_id=?", (row["id"],)).fetchone():
                    raise ValidationError("Cannot delete parts with stock or withdrawal history.")
                self._audit(conn, row, "Deleted", "Demo operator", "Removed unused part")
                conn.execute("DELETE FROM spare_parts WHERE id=?", (row["id"],))
            return True
        except (ValidationError, sqlite3.Error) as e:
            return self._failure(e)

    def withdraw(self, sku, quantity, user, reason, price):
        quantity = numeric(quantity, True)
        price = numeric(price)
        user, reason = clean_text(user), clean_text(reason)
        if quantity <= 0 or not user or not reason:
            raise ValidationError("Positive quantity, operator and reason are required.")
        with self.write() as conn:
            return self._withdraw(conn, sku, quantity, user, reason, price)

    def _withdraw(self, conn, sku, quantity, user, reason, price, occurred_at=None):
        row = self._part(conn, sku)
        if not row or quantity > row["balance"]:
            raise ValidationError("Part not found or insufficient stock.")
        updated = conn.execute("UPDATE spare_parts SET balance=balance-? WHERE id=? AND balance>=?",
                               (quantity, row["id"], quantity))
        if updated.rowcount != 1:
            raise ValidationError("Insufficient stock.")
        balance = row["balance"] - quantity
        total = float(Decimal(str(price)) * quantity)
        now = occurred_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = conn.execute("""INSERT INTO transactions
            (part_id,item_no,sub_component,brand,descriptions,quantity,withdraw_date,withdraw_by,reason,status,price,total_price,balance_after)
            VALUES(?,?,?,?,?,?,?,?,?,'Active',?,?,?)""",
            (row["id"],row["item_no"],row["sub_component"],row["brand"],row["descriptions"],quantity,now,user,reason,price,total,balance))
        self._audit(conn, row, "Withdrawn", user, f"Quantity {quantity}; balance {row['balance']} -> {balance}")
        append_movement(conn,row,"Withdrawal",row["balance"],balance,user,reason,price,reference=f"TX-{cur.lastrowid}",occurred_at=now)
        return {**dict(row), "transaction_id": cur.lastrowid, "quantity": quantity,
                "withdraw_date": now, "withdraw_by": user, "reason": reason,
                "price": price, "total_price": total, "balance": balance}

    def receive(self, sku, quantity, user, reason, price, supplier="", reference=""):
        quantity=numeric(quantity,True)
        price=numeric(price)
        user,reason, supplier, reference=map(clean_text,(user,reason,supplier,reference))
        if quantity<=0 or not user or not reason:
            raise ValidationError("Positive quantity, operator and reason are required.")
        with self.write() as conn:
            return self._receive(conn,sku,quantity,user,reason,price,supplier,reference)

    def _receive(self,conn,sku,quantity,user,reason,price,supplier="",reference="",occurred_at=None):
        row=self._part(conn,sku)
        if not row:
            raise ValidationError("Part not found.")
        before=row["balance"]
        after=before+quantity
        if after>10**9:
            raise ValidationError("Balance exceeds supported limit.")
        conn.execute("UPDATE spare_parts SET balance=? WHERE id=?",(after,row["id"]))
        movement=append_movement(conn,row,"Stock in",before,after,user,reason,price,supplier,reference,occurred_at)
        self._audit(conn,row,"Received",user,f"Quantity {quantity}; balance {before} -> {after}")
        return {"movement_id":movement,"item_no":row["item_no"],"before":before,"after":after,"quantity":quantity}

    def get_movements(self):
        return self.read("SELECT * FROM stock_movements ORDER BY id DESC")

    def add_history(self, data):
        with self.write() as conn:
            row = self._part(conn, data.get("item_no", ""))
            self._audit(conn, row, data.get("action", ""), data.get("operator", ""), data.get("detail", ""))

    def get_history(self, limit=100):
        return self.read("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))

    def get_transactions(self, status=None):
        if status:
            return self.read("SELECT * FROM transactions WHERE status=? ORDER BY id DESC", (status,))
        return self.read("SELECT * FROM transactions ORDER BY id DESC")

    def close_transactions(self):
        with self.write() as conn:
            count = conn.execute("UPDATE transactions SET status='Closed' WHERE status='Active'").rowcount
            if count:
                self._audit(conn, None, "Period closed", "Demo operator", f"{count} transactions closed")
            return count

    def get_order_status(self, item_no):
        df = self.read("SELECT o.status FROM order_status o JOIN spare_parts p ON p.id=o.part_id WHERE p.item_no=?", (item_no,))
        return None if df.empty else df.iloc[0]["status"]

    def update_order_status(self, item_no, status):
        try:
            with self.write() as conn:
                row = self._part(conn, item_no)
                if not row:
                    raise ValidationError("Part not found.")
                conn.execute("INSERT INTO order_status VALUES (?,?,?) ON CONFLICT(part_id) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at",
                             (row["id"],str(status),datetime.now().isoformat()))
            return True
        except (ValidationError, sqlite3.Error) as e:
            return self._failure(e)

    def backup(self):
        dest = self.db_path.parent / "backups" / f"pre_import_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}.db"
        dest.parent.mkdir(exist_ok=True)
        with closing(self._connection()) as src, closing(sqlite3.connect(dest)) as target:
            src.backup(target)
        return dest

    def import_dataframe(self, df):
        try:
            if not {"item_no", "descriptions"}.issubset(df.columns) or df.empty:
                raise ValidationError("Import needs item_no and descriptions and at least one row.")
            rows = []
            seen = set()
            for i, rec in enumerate(df.to_dict("records"), 2):
                try:
                    data = normalize(rec)
                    if data["item_no"] in seen:
                        raise ValidationError("Duplicate SKU in input.")
                    seen.add(data["item_no"])
                    rows.append((rec, data))
                except ValidationError as e:
                    raise ValidationError(f"Row {i}: {e}") from None
            self.backup()
            with self.write() as conn:
                for rec, data in rows:
                    old = self._part(conn, data["item_no"])
                    if old:
                        # Unprovided columns are preserved, including balance.
                        patch = {k: v for k,v in rec.items() if k in FIELDS and not pd.isna(v)}
                        self._update(conn, old, normalize({**dict(old), **patch}), "Excel import")
                    else:
                        self._insert(conn, data, "Excel import")
            return True
        except (ValidationError, sqlite3.Error, OSError) as e:
            return self._failure(e)

    def import_from_excel(self, excel_path):
        try:
            from .excel import read_import
            return self.import_dataframe(read_import(excel_path))
        except Exception as e:
            return self._failure(e)

    def export_to_excel(self, excel_path):
        from .excel import export_parts
        try:
            export_parts(self.get_all_parts(), excel_path)
            return True, "OK"
        except Exception as e:
            self._failure(e)
            return False, self.last_error

    def get_dashboard_stats(self):
        df, tx = self.get_all_parts(), self.get_transactions()
        return dict(total_items=len(df), total_value=inventory_value(df),
                    items_below_min=int(((df.balance>0)&(df.balance<df.min_stock)).sum()),
                    items_out_of_stock=int((df.balance==0).sum()),
                    pending_requests=int((tx.status=="Active").sum()),
                    monthly_issues=int(tx.withdraw_date.str.startswith(datetime.now().strftime("%Y-%m"), na=False).sum()) if not tx.empty else 0)

    def get_stock_status_summary(self):
        df = self.get_all_parts()
        out = df.balance == 0
        low = (df.balance>0)&(df.balance<df.min_stock)
        over = (df.max_stock>0)&(df.balance>df.max_stock)
        return dict(total=len(df), normal=int((~(out|low|over)).sum()), low=int(low.sum()), out=int(out.sum()), over=int(over.sum()))

    def get_urgent_stock_items(self):
        df = self.get_all_parts()
        return df[(df.balance==0)|(df.balance<df.min_stock)|((df.max_stock>0)&(df.balance>df.max_stock))]
