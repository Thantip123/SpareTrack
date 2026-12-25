import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import pandas as pd
from sparetrack.database import DatabaseManager, ValidationError
from sparetrack.analytics import inventory_analytics
from sparetrack.backup import backup_database,restore_copy
from sparetrack.analytics_demo import create_analytics_demo
from sparetrack.migrate_copy import migrate_copy

class StockLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.db=DatabaseManager(self.root/"sparetrack_demo.db")
        self.assertTrue(self.db.add_part(dict(item_no="A",descriptions="Demo",balance=10,min_stock=2,max_stock=20,price_1_supplier_1=5)))
    def tearDown(self):self.temp.cleanup()

    def test_receive_and_withdraw_ledger(self):
        self.db.receive("A",5,"Test","Repair",12,"Supplier","PO-1")
        self.db.withdraw("A",3,"Test","Repair",5)
        rows=self.db.get_movements().sort_values("id")
        self.assertEqual(list(rows.kind),["Opening","Stock in","Withdrawal"])
        self.assertEqual(list(rows.delta),[10,5,-3])
        self.assertEqual(list(rows.after_qty),[10,15,12])
        self.assertEqual(self.db.get_part_by_item("A")["balance"],12)
        self.assertEqual(rows.iloc[1].reference,"PO-1")
        self.assertEqual(len(self.db.get_transactions()),1)

    def test_invalid_receipt_does_not_write(self):
        for q,p in [(0,5),(-1,5),(1.5,5),(2,"NaN")]:
            with self.assertRaises(ValidationError):self.db.receive("A",q,"Test","Repair",p)
        self.assertEqual(len(self.db.get_movements()),1)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)

    def test_atomic_rollback_movement_failure(self):
        with self.db.write() as c:c.execute("CREATE TRIGGER fail_mov BEFORE INSERT ON stock_movements BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaises(sqlite3.Error):self.db.receive("A",5,"Test","Reason",1)
        with self.assertRaises(sqlite3.Error):self.db.withdraw("A",2,"Test","Reason",1)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
        self.assertEqual(len(self.db.get_history()),1)
        self.assertEqual(len(self.db.get_movements()),1)
        self.assertTrue(self.db.get_transactions().empty)

    def test_concurrent_receipts_and_issue(self):
        def run(i):
            if i==0:self.db.withdraw("A",5,"Test","Use",1)
            else:self.db.receive("A",2,"Test","Stock",1)
        with ThreadPoolExecutor(max_workers=4) as p:list(p.map(run,range(4)))
        self.assertEqual(self.db.get_part_by_item("A")["balance"],11)
        self.assertEqual(self.db.get_movements().delta.sum(),11)

    def test_edit_import_adjustments(self):
        self.assertTrue(self.db.update_part("A",dict(balance=9)))
        self.assertTrue(self.db.import_dataframe(pd.DataFrame([dict(item_no="A",descriptions="Demo",balance=7)])))
        self.assertEqual(list(self.db.get_movements().delta),[-2,-1,10])
        self.assertEqual(self.db.get_movements().delta.sum(),7)

    def test_migration_baseline_and_idempotent(self):
        self.db.withdraw("A",2,"Test","Old issue",5)
        with self.db.write() as c:
            c.execute("DROP TABLE stock_movements")
            c.execute("PRAGMA user_version=2")
        migrated=DatabaseManager(self.db.db_path)
        self.assertEqual(len(migrated.get_transactions()),1)
        self.assertEqual(len(migrated.get_movements()),1)
        self.assertEqual(migrated.get_movements().iloc[0].after_qty,8)
        self.assertEqual(len(DatabaseManager(self.db.db_path).get_movements()),1)

    def test_migrate_copy_preserves_source(self):
        with self.db.write() as c:
            c.execute("DROP TABLE stock_movements")
            c.execute("PRAGMA user_version=2")
        before=self.db.db_path.read_bytes()
        folder=migrate_copy(self.db.db_path,self.root/"migrated")
        self.assertEqual(self.db.db_path.read_bytes(),before)
        migrated=DatabaseManager(folder/"sparetrack_demo.db")
        self.assertEqual(migrated.get_movements().iloc[0].after_qty,10)
        with self.assertRaises(FileExistsError):migrate_copy(self.db.db_path,folder)

    def test_backup_restore_isolated(self):
        p=backup_database(self.db)
        self.db.receive("A",3,"Test","New",5)
        folder=restore_copy(p,self.root/"restores")
        restored=DatabaseManager(folder/"sparetrack_demo.db")
        self.assertEqual(restored.get_part_by_item("A")["balance"],10)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],13)
        with self.assertRaises((ValueError,sqlite3.Error)):restore_copy(self.root/"missing.db",self.root)

    def test_legacy_invalid_backup(self):
        p=self.root/"bad.db"
        with closing(sqlite3.connect(p)) as c:
            c.execute("CREATE TABLE spare_parts(id INTEGER)");c.commit()
        with self.assertRaises(ValueError):restore_copy(p,self.root/"restores")

class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.parts=pd.DataFrame([dict(item_no="A",descriptions="A",balance=1,min_stock=2,max_stock=15),dict(item_no="B",descriptions="B",balance=8,min_stock=2,max_stock=12),dict(item_no="C",descriptions="C",balance=0,min_stock=0,max_stock=0)])
        self.now=datetime(2026,12,25)
        self.tx=pd.DataFrame([dict(item_no="A",withdraw_date=f"2026-{m:02}-10 09:00:00",quantity=3,total_price=300) for m in (8,9,10,11)]+[dict(item_no="B",withdraw_date="2026-11-10 09:00:00",quantity=1,total_price=10)])
    def test_abc_forecast_and_reorder(self):
        rows={r["sku"]:r for r in inventory_analytics(self.parts,self.tx,14,self.now)}
        self.assertEqual(rows["A"]["abc"],"A")
        self.assertEqual(rows["A"]["forecast"],3)
        self.assertEqual(rows["A"]["reorder_point"],4)
        self.assertEqual(rows["A"]["suggested_qty"],14)
        self.assertIsNone(rows["B"]["forecast"])
        self.assertEqual(rows["C"]["abc"],"N/A")
        self.assertEqual(rows["C"]["suggested_qty"],0)
    def test_insufficient_history_min_max(self):
        rows=inventory_analytics(self.parts,self.tx.tail(1),14,self.now)
        self.assertTrue(all(r["forecast"] is None for r in rows))
        self.assertEqual(next(r for r in rows if r["sku"]=="A")["suggested_qty"],14)
    def test_bad_lead_time(self):
        with self.assertRaises(ValueError):inventory_analytics(self.parts,self.tx,0,self.now)
    def test_max_is_cap(self):
        self.parts.loc[0,"max_stock"]=3
        r=next(r for r in inventory_analytics(self.parts,self.tx,365,self.now) if r["sku"]=="A")
        self.assertIn("Review",r["status"])
        self.assertEqual(r["suggested_qty"],2)
    def test_demo_separate_and_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            p=create_analytics_demo(Path(d)/"demo",self.now)
            db=DatabaseManager(p/"sparetrack_demo.db")
            rows=inventory_analytics(db.get_all_parts(),db.get_transactions(),14,self.now)
            self.assertEqual(len(rows),8)
            self.assertTrue(any(r["forecast"] is not None for r in rows))
            self.assertGreater(len(db.get_movements()),80)
            with self.assertRaises(FileExistsError):create_analytics_demo(p,self.now)
