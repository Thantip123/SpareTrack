"""Headless integration tests for the UI controller methods (not GUI rendering)."""
import unittest
from unittest.mock import MagicMock, patch
from tempfile import TemporaryDirectory
from pathlib import Path
from sparetrack.database import DatabaseManager
from sparetrack.ui.withdrawal import WithdrawalUI
from sparetrack.ui.inventory import InventoryUI

class UILogicTests(unittest.TestCase):
    def test_confirm_uses_atomic_service_and_clears_form(self):
        app=WithdrawalUI()
        app.db=MagicMock()
        app.db.withdraw.return_value={"transaction_id":1}
        app.selected_item_var=MagicMock()
        app.selected_item_var.get.return_value="DEMO-001 - Bearing"
        app.withdraw_quantity_var=MagicMock()
        app.withdraw_quantity_var.get.return_value="2"
        app.withdraw_user_var=MagicMock()
        app.withdraw_user_var.get.return_value="Demo"
        app.withdraw_reason_var=MagicMock()
        app.withdraw_reason_var.get.return_value="Service"
        app.withdraw_price_var=MagicMock()
        app.withdraw_price_var.get.return_value="4.25"
        for method in ["clear_withdraw_form","load_data","refresh_all","sync_to_excel","_show_receipt"]:
            setattr(app,method,MagicMock())
        app.root=None
        with patch("sparetrack.ui.withdrawal.messagebox.askyesno",return_value=True):
            app.confirm_withdraw()
        app.db.withdraw.assert_called_once_with("DEMO-001",2,"Demo","Service","4.25")
        app.clear_withdraw_form.assert_called_once()
        app._show_receipt.assert_called_once_with({"transaction_id":1})

    def test_reprint_does_not_mutate_stock(self):
        with TemporaryDirectory() as directory:
            app=WithdrawalUI()
            db=DatabaseManager(Path(directory)/"db.sqlite")
            db.add_part(dict(item_no="X",descriptions="Demo",balance=3))
            tx=db.withdraw("X",1,"Operator","Repair",2)
            app.db=db
            app.tree2=MagicMock()
            app.tree2.selection.return_value=[str(tx["transaction_id"])]
            app._show_receipt=MagicMock()
            app.reprint_requisition()
            app._show_receipt.assert_called_once()
            self.assertEqual(db.get_part_by_item("X")["balance"],2)
            self.assertEqual(len(db.get_transactions()),1)
    def test_invalid_nan_form_does_not_save(self):
        app=InventoryUI()
        app.root=None
        app.entries={}
        for key,value in {"item_no":"X","descriptions":"Demo","price_1_supplier_1":"nan"}.items():
            entry=MagicMock()
            entry.get.return_value=value
            app.entries[key]=entry
        with patch("sparetrack.ui.inventory.messagebox.showerror"):
            self.assertIsNone(app.get_form_data())
