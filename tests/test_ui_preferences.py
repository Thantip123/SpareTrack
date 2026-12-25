"""Headless tests for the Phase 2 presentation contract."""
import tempfile
import unittest
from pathlib import Path
from sparetrack.database import FIELDS
from sparetrack.ui.minimal import COLUMN_GROUPS, TABLE_COLUMNS, ZOOMS, load_zoom, save_zoom

class UIPreferencesTests(unittest.TestCase):
    def test_all_fields_retained(self):
        self.assertCountEqual(TABLE_COLUMNS, FIELDS)
        self.assertEqual(len(TABLE_COLUMNS),len(set(TABLE_COLUMNS)))
        for group in COLUMN_GROUPS.values():
            self.assertTrue(set(group).issubset(FIELDS))

    def test_zoom_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"ui_preferences.json"
            for value in ZOOMS:
                save_zoom(path,value)
                self.assertEqual(load_zoom(path),value)
            with self.assertRaises(ValueError):
                save_zoom(path,900)

    def test_missing_bad_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"ui_preferences.json"
            self.assertEqual(load_zoom(path),100)
            for value in ('invalid','{"zoom":900}','null','{"zoom":null}'):
                path.write_text(value,encoding="utf-8")
                self.assertEqual(load_zoom(path),100)
