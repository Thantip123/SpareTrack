import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from sparetrack.database import DatabaseManager, ValidationError
from sparetrack.demo import seed_demo
from sparetrack.reports import ReportGenerator

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = DatabaseManager(self.root / "test.db")
        self.add("A", 10)
    def tearDown(self):
        self.tmp.cleanup()
    def add(self, sku, stock):
        self.assertTrue(self.db.add_part(dict(item_no=sku, descriptions="Test part", balance=stock,
            min_stock=2,max_stock=20,price_1_supplier_1=5.25)), self.db.last_error)
    def test_duplicate_case_insensitive(self):
        self.assertFalse(self.db.add_part(dict(item_no="a", descriptions="Duplicate")))
        self.assertEqual(len(self.db.get_all_parts()),1)
    def test_update_only_target_and_stable_id(self):
        self.add("B",3)
        old_id=self.db.get_part_by_item("A")["id"]
        self.assertTrue(self.db.update_part("A",dict(balance=8)))
        self.assertEqual(self.db.get_part_by_item("A")["id"],old_id)
        self.assertEqual(self.db.get_part_by_item("B")["balance"],3)
        self.assertFalse(self.db.update_part("A",dict(item_no="C")))
    def test_invalid_numbers_and_limits(self):
        for data in [dict(balance=-1),dict(balance=1.5),dict(price_1_supplier_1=float("inf")),dict(min_stock=25),dict(descriptions="")]:
            self.assertFalse(self.db.update_part("A",data),data)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
    def test_atomic_success_and_snapshots(self):
        receipt=self.db.withdraw("A",3,"Demo","Service",5.25)
        self.assertEqual(receipt["balance"],7)
        self.assertEqual(receipt["total_price"],15.75)
        tx=self.db.get_transactions().iloc[0]
        self.assertEqual(tx["quantity"],3)
        self.assertEqual(tx["balance_after"],7)
        self.assertEqual(self.db.get_history().iloc[0]["action"],"Withdrawn")
        self.assertTrue(self.db.update_part("A",dict(descriptions="Changed")))
        self.assertEqual(self.db.get_transactions().iloc[0]["descriptions"],"Test part")
        self.assertFalse(self.db.delete_part("A"))
    def test_reject_insufficient_and_invalid(self):
        for q in [11,0,-1,1.25]:
            with self.assertRaises(ValidationError):
                self.db.withdraw("A",q,"Demo","Service",5)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
        self.assertTrue(self.db.get_transactions().empty)
    def test_injected_audit_failure_rolls_back_stock_and_transaction(self):
        with self.db.write() as conn:
            conn.execute("CREATE TRIGGER fail_audit BEFORE INSERT ON history BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaises(sqlite3.Error):
            self.db.withdraw("A",2,"Demo","Service",5)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
        self.assertTrue(self.db.get_transactions().empty)
    def test_concurrent_withdrawals(self):
        def issue():
            try:
                self.db.withdraw("A",7,"Demo","Service",1)
                return True
            except ValidationError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _: issue(),range(2)))
        self.assertEqual(sum(results),1)
        self.assertEqual(self.db.get_part_by_item("A")["balance"],3)
    def test_import_upsert_preserves_other_records(self):
        self.add("B",3)
        before=self.db.get_part_by_item("A")["id"]
        self.assertTrue(self.db.import_dataframe(pd.DataFrame([{"item_no":"A","descriptions":"Updated"}])))
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
        self.assertEqual(self.db.get_part_by_item("A")["id"],before)
        self.assertEqual(len(self.db.get_all_parts()),2)
        self.assertEqual(len(list((self.root/"backups").glob("*.db"))),1)
    def test_invalid_import_all_or_nothing(self):
        rows=[{"item_no":"A","descriptions":"Updated","balance":2},{"item_no":"C","descriptions":"Bad","balance":-1}]
        self.assertFalse(self.db.import_dataframe(pd.DataFrame(rows)))
        self.assertEqual(self.db.get_part_by_item("A")["balance"],10)
        self.assertIsNone(self.db.get_part_by_item("C"))
    def test_import_duplicate_rejected(self):
        self.assertFalse(self.db.import_dataframe(pd.DataFrame([{"item_no":"A","descriptions":"One"},{"item_no":"a","descriptions":"Two"}])))
    def test_excel_roundtrip(self):
        self.add("0002",4)
        path=self.root/"parts.xlsx"
        self.assertTrue(self.db.export_to_excel(path)[0])
        other=DatabaseManager(self.root/"other.db")
        self.assertTrue(other.import_from_excel(path),other.last_error)
        self.assertEqual(other.get_part_by_item("0002")["balance"],4)
    def test_period_and_monthly_metrics(self):
        self.db.withdraw("A",1,"Demo","Service",5.25)
        self.db.withdraw("A",2,"Demo","Service",5.25)
        with self.db.write() as conn:
            conn.execute("UPDATE transactions SET withdraw_date='2000-01-01 00:00:00' WHERE id=1")
        stats=self.db.get_dashboard_stats()
        self.assertEqual(stats["monthly_issues"],1)
        self.assertEqual(stats["total_value"],36.75)
        self.assertEqual(self.db.close_transactions(),2)
        self.assertEqual(self.db.close_transactions(),0)
        self.assertEqual(len(self.db.get_transactions("Closed")),2)
    def test_demo_idempotent(self):
        demo=DatabaseManager(self.root/"demo.db")
        seed_demo(demo)
        self.assertEqual(len(demo.get_all_parts()),8)
        seed_demo(demo)
        self.assertEqual(len(demo.get_all_parts()),8)
        self.assertTrue(all(demo.get_all_parts().item_no.str.startswith("DEMO-")))
    def test_pdf_reports_and_reprint_no_stock_change(self):
        receipt=self.db.withdraw("A",1,"Demo","<Service>",5.25)
        p=Path(ReportGenerator.generate_requisition(receipt,self.root/"receipt.pdf"))
        self.assertTrue(p.read_bytes().startswith(b"%PDF"))
        p=Path(ReportGenerator.generate_period_report(self.db.get_transactions(),self.db.get_all_parts(),self.root/"summary.pdf"))
        self.assertTrue(p.read_bytes().startswith(b"%PDF"))
        self.assertEqual(self.db.get_part_by_item("A")["balance"],9)
        self.assertEqual(len(self.db.get_transactions()),1)
    def test_delete_unused_and_order_status(self):
        self.add("B",0)
        self.assertTrue(self.db.update_order_status("B","Ordered"))
        self.assertEqual(self.db.get_order_status("B"),"Ordered")
        self.assertTrue(self.db.delete_part("B"))
        self.assertIsNone(self.db.get_order_status("B"))
    def test_reject_legacy_database(self):
        p=self.root/"legacy.db"
        c = sqlite3.connect(p)
        try:
            c.execute("CREATE TABLE spare_parts(id INTEGER)")
            c.commit()
        finally:
            c.close()
        with self.assertRaises(ValidationError): DatabaseManager(p)
    def test_stale_edit(self):
        self.db.withdraw("A",1,"Demo","Service",0)
        self.assertFalse(self.db.update_part("A",dict(balance=11),expected_balance=10))
        self.assertEqual(self.db.get_part_by_item("A")["balance"],9)
    def test_status_counts(self):
        self.add("B",0);self.add("C",1);self.add("D",25)
        stats=self.db.get_stock_status_summary()
        self.assertEqual(stats,dict(total=4,normal=1,out=1,low=1,over=1))

class ImportIntegrationTests(unittest.TestCase):
    def test_database_failure_during_import_rolls_back_all_rows(self):
        with tempfile.TemporaryDirectory() as d:
            db=DatabaseManager(Path(d)/"test.db")
            db.add_part({"item_no":"A","descriptions":"Original","balance":10})
            with db.write() as conn:
                conn.execute("CREATE TRIGGER reject_new BEFORE INSERT ON spare_parts WHEN NEW.item_no='B' BEGIN SELECT RAISE(ABORT,'test'); END")
            self.assertFalse(db.import_dataframe(pd.DataFrame([
                {"item_no":"A","descriptions":"Changed","balance":2},
                {"item_no":"B","descriptions":"New","balance":3}])))
            self.assertEqual(db.get_part_by_item("A")["balance"],10)
            self.assertIsNone(db.get_part_by_item("B"))

    def test_legacy_positional_format_recognized(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            db=DatabaseManager(d/"test.db")
            rows=[[None]*39 for _ in range(4)]
            rows[2][0]="Item"; rows[2][3]="Descriptions"
            rows[3][0]="001"; rows[3][3]="Legacy synthetic part"
            rows[3][4]=3; rows[3][25]=4; rows[3][27]=7
            p=d/"legacy.xlsx"
            pd.DataFrame(rows).to_excel(p,index=False,header=False)
            # Ensure all 39 positional columns exist.
            from openpyxl import load_workbook
            book=load_workbook(p); book.active.cell(3,39,"Repair"); book.save(p)
            self.assertTrue(db.import_from_excel(p),db.last_error)
            self.assertEqual(db.get_part_by_item("001")["balance"],4)
