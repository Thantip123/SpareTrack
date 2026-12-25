# v3.0.0-rc.1 — Phase 4

- Replace analytics pandas Timedelta construction with standard-library timedelta.
- Pin tested direct runtime dependencies; no schema or feature changes.
- Isolated release self-check CLI, automated regression test, Windows packaging self-check and SHA256 checksum.
- GitHub Windows test and manual build-artifact workflows; not yet run remotely.
- English/Thai documentation, schema/architecture diagrams, CV/interview preparation and silent screenshot walkthrough.
- 47 automated tests passed in Linux with DeprecationWarning promoted to error; Linux GUI smoke passed. Windows release validation pending.

# Version 3.0 — Phase 3

- Separate v3 data folder and additive schema migration with opening ledger balances; copy-migration CLI preserves the source.
- Atomic receipts and structured stock movements for opening, withdrawal, receipt and balance adjustments/imports.
- Read-only ABC and simple 3-complete-month forecasts, guarded min/max reorder recommendations; synthetic 6-month generator.
- Verified SQLite backup and non-destructive restore copy; seven responsive pages.
- Fixed-margin chart layout replacing constrained layout.
- 46 automated tests and expanded GUI smoke. Windows Phase 3: 46 automated tests and GUI smoke passed (user-provided logs); deprecation warnings observed. Windows EXE and manual verification pending.

# Version 2.0 — Phase 2.1

- Adaptive table sizing and typed sorting; modal part editor, withdrawal preview.
- Dashboard cards and period filters, softer stock states and app icon.
- 32 tests and Windows GUI smoke passed (user-provided log); chart layout warning noted.

# Phase 2 and Phase 1

- Refactored original single file into UI modules, transactional SQLite repository, Excel adapter, reporting and demo seed.
- Data integrity, immutable SKU, guarded withdrawals, validated imports, atomic rollback, audit snapshots and safe PDF reprint.
- Responsive menu, font size selection and persistent preferences. No company data included.
