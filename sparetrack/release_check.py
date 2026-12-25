"""Isolated release self-check, also callable from the windowed Windows bundle."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

def run_check():
    from .database import DatabaseManager, ValidationError
    from .demo import seed_demo
    from .analytics_demo import create_analytics_demo
    from .analytics import inventory_analytics
    from .backup import backup_database, verify_database, restore_copy
    from .reports import ReportGenerator
    from PIL import Image
    checks = []
    with TemporaryDirectory(prefix="sparetrack-check-") as tmp:
        root = Path(tmp)
        db = DatabaseManager(root / "test.db")
        seed_demo(db)
        if len(db.get_all_parts()) != 8:
            raise RuntimeError("Seed mismatch")
        checks.append("SQLite schema and demo seed")
        db.receive("DEMO-001", 4, "Demo check", "Receipt", 180)
        receipt = db.withdraw("DEMO-001", 2, "Demo check", "Issue", 180)
        if receipt["balance"] != 20 or len(db.get_movements()) != 12:
            raise RuntimeError("Movement mismatch")
        try:
            db.withdraw("DEMO-001", 9999, "Demo check", "Invalid issue", 180)
        except ValidationError:
            pass
        else:
            raise RuntimeError("Invalid issue accepted")
        if db.get_part_by_item("DEMO-001")["balance"] != 20:
            raise RuntimeError("Stock changed after rejected issue")
        checks.append("Stock in, withdrawal, movement ledger and validation")
        pdf = root / "receipt.pdf"
        ReportGenerator.generate_requisition(receipt, pdf)
        if not pdf.read_bytes().startswith(b"%PDF"):
            raise RuntimeError("PDF output invalid")
        sheet = root / "demo.xlsx"
        if not db.export_to_excel(sheet)[0] or not sheet.exists():
            raise RuntimeError("Excel output failed")
        checks.append("PDF and Excel output")
        backup = backup_database(db)
        verify_database(backup)
        restore = restore_copy(backup, root)
        restored = DatabaseManager(restore / "sparetrack_demo.db")
        if restored.get_part_by_item("DEMO-001")["balance"] != 20:
            raise RuntimeError("Backup restore mismatch")
        checks.append("Verified isolated backup and restore")
        demo = create_analytics_demo(root / "analytics")
        analytic_db = DatabaseManager(demo / "sparetrack_demo.db")
        rows = inventory_analytics(analytic_db.get_all_parts(), analytic_db.get_transactions())
        if len(rows) != 8 or not any(row["forecast"] is not None for row in rows):
            raise RuntimeError("Analytics demo mismatch")
        checks.append("Synthetic history, ABC and forecast")
        with Image.open(Path(__file__).resolve().parents[1] / "assets" / "sparetrack.png") as image:
            image.verify()
        checks.append("Bundled icon asset")
    return checks

def write_report(path):
    path = Path(path)
    try:
        checks = run_check()
        report = {"status": "ok", "checks": checks, "python": sys.version.split()[0]}
        status = 0
    except Exception as exc:
        report = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc)}
        status = 1
    # Explicit destination, never overwrite an existing report.
    with path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
    return status
