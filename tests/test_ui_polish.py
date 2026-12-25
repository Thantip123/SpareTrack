import unittest
from datetime import datetime
from decimal import Decimal
import pandas as pd
from sparetrack.database import ValidationError
from sparetrack.ui.polish import allocate_widths, sort_key, period_transactions, withdrawal_preview

class UIPolishTests(unittest.TestCase):
    def test_widths_fill_large_viewport(self):
        widths=allocate_widths({"sku":100,"desc":200},{"sku":1,"desc":3},700)
        self.assertEqual(sum(widths.values()),700)
        self.assertGreater(widths["desc"],widths["sku"])

    def test_widths_preserve_minimum_on_small_screen(self):
        self.assertEqual(allocate_widths({"a":100,"b":200},{},150),{"a":100,"b":200})

    def test_sort_numeric_not_lexicographic(self):
        self.assertEqual(sorted(["12","2","1"],key=lambda v:sort_key(v,True)),["1","2","12"])

    def test_period_filter(self):
        df=pd.DataFrame({"withdraw_date":["2026-12-24 08:00:00","2026-11-30 08:00:00","2026-09-01 08:00:00","bad","2027-01-01 00:00:00"]})
        now=datetime(2026,12,25)
        self.assertEqual(len(period_transactions(df,"This month",now)),1)
        self.assertEqual(len(period_transactions(df,"Last 30 days",now)),2)
        self.assertEqual(len(period_transactions(df,"Last 90 days",now)),2)
        self.assertEqual(len(period_transactions(df,"All time",now)),5)

    def test_preview_values(self):
        result=withdrawal_preview(18,"2","180.00")
        self.assertEqual(result["after"],16)
        self.assertEqual(result["total"],Decimal("360.00"))

    def test_preview_rejects_bad_values_and_overwithdrawal(self):
        for quantity,price in [("0","1"),("-1","2"),("1.5","2"),("3","NaN"),("19","1")]:
            with self.assertRaises(ValidationError):
                withdrawal_preview(18,quantity,price)
