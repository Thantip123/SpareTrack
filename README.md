# SpareTrack — Maintenance Inventory & Analytics
**v3.0.0-rc.1 · Phase 4 · Portfolio release candidate**

Python/Tkinter desktop inventory management for maintenance spare parts. An internship-inspired project with fictional inventory and independently generated demo data. No original company database, executable, logo or actual supplier information is included.

![SpareTrack dashboard (Linux synthetic demo)](docs/screenshots/dashboard.png)

[Silent screenshot walkthrough](docs/SpareTrack_demo_walkthrough.mp4) · [Thai setup guide](README_TH.md) · [Release checklist](docs/RELEASE_CHECKLIST.md) · [Portfolio and CV](docs/PORTFOLIO.md)

## Features

- **Dashboard** — current stock KPIs, status charts, usage charts and activity.
- **Inventory** — search, filters, CRUD, photos, machine and supplier fields, Excel upsert/export. Table column widths adapt to the window; sorting persists on refresh.
- **Withdrawal** — atomic balance deduction, transaction snapshot, audit and movement ledger; live preview, PDF receipt, safe reprint and period closing.
- **Stock control** — min/max classification, order-status tracking.
- **Stock in** — quantity, operator, reason, receipt cost, supplier, reference and preview. Cost is held in the movement; receiving does not automatically change supplier quotes or order status.
- **Inventory analytics** — ABC classification, observed monthly consumption, simple forecast and reorder recommendations.
- **Data tools** — validated SQLite backup and restore into a separate new folder.
- Adjustable 85–150% text size; responsive sidebar/top navigation. Windows EXE build script included.

## Quick start (Windows, Python 3.12)

Extract the ZIP, open the inner `SpareTrack_Phase4` folder containing `main.py` and `requirements.txt` in VS Code, open a PowerShell terminal and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m sparetrack.analytics_demo --directory local-demo-phase4-analytics
$env:SPARETRACK_DATA_DIR = "$PWD\local-demo-phase4-analytics"
.\.venv\Scripts\python.exe main.py
```

The demo generator **refuses to overwrite an existing folder**. Run it once; on subsequent launches only set the environment variable and run main.py. Choose a different `--directory` for an additional independent demo. Demo has 8 synthetic SKUs and 6 complete months of generated stock movements (some intermittent demand). The standard fresh app creates 8 parts and 2 withdrawal transactions; its forecast will initially show N/A. The default live data folder is `%LOCALAPPDATA%\SpareTrack\v3`, isolated from v2 but shared with Phase 3 if no environment variable is set. Always set SPARETRACK_DATA_DIR to the separate Phase 4 demo when testing. All screenshots under docs/screenshots were captured on Linux with demo data, not Windows.

## Data and integrity

SQLite schema version 3 adds stock_movements. Opening balance, receiving, withdrawal and balance-changing edits/imports produce a structured ledger entry in the same transaction as stock and audit updates. No retroactive movement reconstruction. Stock cannot be negative. An unused zero-stock part can be removed; existing ledger snapshots retain the SKU and description. A deleted SKU can be reused, so inspect part IDs for lineage. SKU renaming is rejected. Receipt quantity must be positive; over Max is a warning, not a hard cap. Excel import is atomic upsert, may change balances, and creates a prior backup. PDF reprint does not change stock.

### Optional migration from Phase 2

Never point Phase 3 at production data or the original internship database. If you have an authorized **Phase 2 demo** DB, close Phase 2, then:

```powershell
.\.venv\Scripts\python.exe -m sparetrack.migrate_copy "C:\path\to\phase2\sparetrack_demo.db" --directory "$PWD\migrated-demo"
$env:SPARETRACK_DATA_DIR = "$PWD\migrated-demo"
.\.venv\Scripts\python.exe main.py
```

The tool opens the source read-only, copies SQLite using backup API, validates and upgrades only the copy. The new ledger begins at migration-time balance; historic withdrawals remain in Withdrawal history and analytics, not duplicated in the ledger. Photos/settings are not migrated. The app supports an explicitly selected v2 database (upgrades it in place); use the copy tool instead to protect originals. Legacy company schema is rejected.

## Analytics methodology

- ABC uses actual withdrawal cost snapshots over the trailing 365 days. Rank descending by cost; A covers the first 80%, B the following 15%, C the rest (the item crossing a cutoff remains in the prior band). Zero value = N/A. This is usage value, not current inventory valuation.
- Forecast is the arithmetic mean of the previous 3 **complete** calendar months' quantities. Requires an earlier observed withdrawal for the same SKU and at least two non-zero months within the window. Unobserved months in that covered window are treated as zero recorded use, not proof of no demand. If insufficient, display N/A. This is a baseline, **not a trained ML model**, no accuracy claim or demand guarantee.
- Reorder point = Min + ceiling(forecast × lead days / 30). Without forecast, use Min. If balance <= point, recommend bringing balance to Max when defined, else to point + ceiling(monthly forecast) (or Min if no forecast). Never suggest beyond defined Max; flag when point exceeds Max. Lead days 1–365. No orders placed automatically; actual lead time, stock on order, variability, cost and business constraints must be reviewed.
- Observed monthly chart displays recorded issue totals for months with transactions among the most recent 6 completed months. Months without records are not inferred.
- No data or stock writes are made by analytics. Calculations do not incorporate reservations, purchase commitments, service levels, or seasonal fit.

## Backup and restore

Data tools creates a verified SQLite snapshot in the current data directory's backups/ folder. Restore copy uses a selected Phase 3 backup and creates a new restored folder, never replaces the live database. Close app, set SPARETRACK_DATA_DIR to the displayed folder, restart. SQLite only: images, UI settings, PDF/Excel outputs are excluded. Back these up separately if needed. Keep copies private.

## Architecture

![Desktop architecture](docs/diagrams/architecture.png)

![SQLite ER diagram, selected fields](docs/diagrams/erd.png)


| Module | Responsibility |
|---|---|
| main.py | Entry point and UI composition |
| sparetrack/database.py | SQLite transactions, validation, schema migration |
| sparetrack/stock.py | Stock movement schema and append |
| sparetrack/analytics.py | Pure ABC, forecast and reorder calculations |
| sparetrack/analytics_demo.py | Synthetic six-month demo generator |
| sparetrack/backup.py / migrate_copy.py | Verified copy and restore |
| sparetrack/ui/advanced.py | New workflow and analytics pages |
| sparetrack/ui/minimal.py | Existing responsive shell and tables |
| sparetrack/excel.py / reports.py | Excel and PDF functionality |
| tests/ | Regression, integration and real-window smoke |

## Test and build

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\smoke_ui.py
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

47 automated tests passed on Linux/Python 3.12 with DeprecationWarning treated as an error. Real-window GUI smoke also passed 7 pages and 4 sizes. Phase 3 previously passed 46 tests and GUI smoke on Windows (user-provided log). Phase 4 still needs Windows testing, actual EXE build and native PDF/GUI verification.

The PowerShell build installs pinned direct runtime dependencies and the bounded PyInstaller build dependency, runs tests, creates dist/SpareTrack.exe and runs its isolated self-test with a JSON report. It writes SHA256SUMS.txt. This is a release candidate: Windows build and GitHub Actions have not been run here. Transitive packages are resolved by pip, not a platform-independent lockfile.

To exercise the same self-test from source (new report path required):

```powershell
.\.venv\Scripts\python.exe main.py --self-test "$env:TEMP\sparetrack-rc-$([guid]::NewGuid()).json"
```

See [Release checklist](docs/RELEASE_CHECKLIST.md), [test output](test-results.txt), [demo script](docs/DEMO_SCRIPT.md) and [interview guide](docs/INTERVIEW.md).

## Portfolio and limitations

Single local SQLite application, no user authentication or cloud sync. Forecast is intentionally simple and limited by recorded history; no production deployment or accuracy claims. Existing Thai/English UI labels retained. Matplotlib chart layout changed from constrained layout to fixed margins to avoid collapsed axes during resizing; verify on Windows including long labels. A very small window at large fonts requires scrolling. Obtain company permission before publishing derived source. Use only fictional data and screenshots. Start with a private repository, review staged files, then publish a GitHub Release with the EXE if permitted. No license assigned.
