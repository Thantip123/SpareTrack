"""SpareTrack desktop entry point."""
import sys
import tkinter as tk
from pathlib import Path
from sparetrack.config import setup_logging
from sparetrack.ui.application import ApplicationUI
from sparetrack.ui.minimal import MinimalLayout
from sparetrack.ui.advanced import AdvancedUI
from sparetrack.ui.inventory import InventoryUI
from sparetrack.ui.withdrawal import WithdrawalUI
from sparetrack.ui.dashboard import DashboardUI

class SparePartsApp(AdvancedUI, MinimalLayout, ApplicationUI, InventoryUI, WithdrawalUI, DashboardUI):
    pass

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from sparetrack.release_check import write_report
        sys.exit(write_report(sys.argv[2]))
    if len(sys.argv) != 1:
        sys.exit("Usage: main.py [--self-test REPORT.json]")
    setup_logging()
    # Windows system DPI awareness: use Tk native scaling rather than forcing 1.0.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    root.iconphoto(True,tk.PhotoImage(file=str(Path(__file__).resolve().parent / "assets" / "sparetrack.png")))
    app = SparePartsApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
