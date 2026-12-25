# Interview preparation
| Question | Suggested answer |
|---|---|
| Why SQLite? | Embedded, file-based storage fits a single-user desktop demo and needs no external server. I enforce constraints and use explicit transactions. It is not designed as a multi-site ERP. |
| How do you prevent negative stock? | Validate quantity and stock, start a BEGIN IMMEDIATE transaction, then update using a balance guard. A failed write rolls back stock, history, transaction and ledger. |
| Why use stable IDs? | SKU is unique case-insensitively; numeric IDs link records. Transaction snapshots preserve the historical item, price and balance. |
| What happens if receipt PDF fails? | Stock and history are committed by the database service; PDF generation is a separate operation and can be retried through reprint without another stock deduction. |
| How does forecasting work? | A simple average of three completed months of recorded withdrawals; it requires earlier history and at least two nonzero months. Insufficient data displays N/A. It is not ML and has no measured predictive accuracy. |
| What is ABC analysis? | Rank by trailing 365-day withdrawal cost; classify by cumulative usage value across 80/95% thresholds, with crossing items staying in the prior group. |
| What is a reorder point? | Min plus estimated demand during lead time; in sparse history use Min. Recommend stocking to Max (or the defined fallback) when balance reaches the point. Human review is required. |
| How did you test? | Automated validation, rollbacks, concurrent writes, imports, reports, analytics and backups; real-window smoke verifies seven pages, zoom, filters and stock-in. A packaged self-check uses temporary data. |
| Why backup instead of just copying a DB file? | SQLite backup API takes a consistent snapshot; restore validates it and creates a separate directory rather than replacing the current database. |
| What are limits? | Single local database, no login/role model, no cloud or ERP integration, no stock reservation or purchase-order commitments, no forecast accuracy validation; PDF Thai rendering depends on fonts. |
| What was your role? | Describe the original internship work, your redesign decisions, your Windows test runs and your own understanding. Be explicit about AI-assisted revisions. |
