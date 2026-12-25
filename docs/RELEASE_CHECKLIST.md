# Phase 4 | Release checklist (Windows / GitHub)
## A. Local validation
1. Extract to a new folder. In VS Code open the inner **SpareTrack_Phase4** folder (where main.py and requirements.txt exist).
2. Open PowerShell and run these commands, one at a time.

```powershell
Get-Location
Test-Path .\requirements.txt
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -W error::DeprecationWarning -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\smoke_ui.py
```

Expected: True, Python 3.12.x, Ran 47 tests / OK, GUI smoke passed. Intentional validation logs from negative tests are normal. Test failures or warnings must be investigated rather than suppressed.

3. Create an independent demo and launch. Run the generator once; if the folder exists, select a new name.

```powershell
.\.venv\Scripts\python.exe -m sparetrack.analytics_demo --directory local-demo-phase4-analytics
$env:SPARETRACK_DATA_DIR = "$PWD\local-demo-phase4-analytics"
.\.venv\Scripts\python.exe main.py
```

4. Manual checks (use synthetic data only; record pass/fail):
- Dashboard, all seven pages, text zoom 85–150%, maximize/restore, long text and Thai labels.
- Create an item, search, edit, attach a fictional image, Excel import/export; reject duplicate/negative records.
- Receive 4 units, withdraw 2, check the before/after stock, audit entries and ledger; reject excess quantity.
- Open PDF and reprint; verify Thai glyphs, complete text, and unchanged stock.
- Analytics: six-month dataset, lead days 14, ABC and reorder recommendations; with basic demo forecast N/A.
- Backup and restore copy; choose the restored directory and restart; compare stock without changing source.
- Close window and ensure app can reopen. Check settings persist.

## B. Build the Windows executable
Close any running SpareTrack EXE. In project terminal:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Outputs: dist/SpareTrack.exe, dist/self-test-*.json, dist/SHA256SUMS.txt. Self-test JSON must show status ok. Then launch the actual EXE from the same terminal with the isolated demo environment:

```powershell
$env:SPARETRACK_DATA_DIR = "$PWD\local-demo-phase4-analytics"
Start-Process .\dist\SpareTrack.exe
Get-FileHash .\dist\SpareTrack.exe -Algorithm SHA256
```

Repeat key manual checks with the EXE. A self-test is not a GUI test. Windows may show a warning on unsigned executables; do not disable security protection. No signed installer is provided. Independently confirm the binary came from your own trusted build.

## C. GitHub (after permission)
The original tool was internship work. Confirm that you own this source or have explicit permission to publish derived code and demo screenshots. No original company database or original EXE is in this package. The sample data is fictional, but sanitizing data alone does not establish rights to the code. Until cleared, do not upload to external services (including private GitHub).

1. After permission, create a new **private**, empty repository named SpareTrack in GitHub. Do not initialize it with README (already included).
2. In VS Code terminal in the inner source folder:

```powershell
git init -b main
git status --short
git add .
git diff --cached --stat
git diff --cached --name-only
```

Review every staged file: no .venv, live database, real photos, credentials, logs, reports, backups, company source archives or EXEs. Only data/demo.db and data/demo_inventory.xlsx are intentional synthetic data exceptions.
3. Commit and connect to your actual repository URL:

```powershell
git commit -m "Prepare SpareTrack portfolio release candidate"
git remote add origin https://github.com/YOUR-USERNAME/SpareTrack.git
git push -u origin main
```

4. Check Actions / Windows tests. Optionally run Build Windows EXE manually to produce a Windows build artifact. Workflows have not been executed here. Do not claim remote CI passed until it has.
5. Once Windows manual and packaging validation pass, create GitHub Release. Use tag v3.0.0-rc.1 and mark pre-release until final checks pass. Attach your verified EXE and SHA256SUMS.txt rather than committing EXE to Git. No license assigned; select a license only after ownership/permission is clear. Make public only with permission and a final review of files and history.

## D. Release gates
| Gate | Current state |
|---|---|
| 46 Phase 3 unit tests + Windows smoke | Passed (user logs) |
| 47 Phase 4 automated tests (Linux) | Passed |
| Phase 4 GUI smoke (Linux) | Passed |
| Phase 4 Windows dependency install and tests | Pending |
| Native Windows EXE + packaged self-test | Pending |
| Windows manual and PDF/Thai checks | Pending |
| Company permission and GitHub review | Pending |
| GitHub Actions and actual release | Pending |

Never overwrite previous phase folders; back up your own authorized data separately. Do not claim production readiness or ML performance.
