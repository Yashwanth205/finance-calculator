# Engineering & Analytical Decisions

## 1. Architecture Decisions
- **SQLite + DuckDB Hybrid:** SQLite (`backend/revenue_intelligence.db`) provides durable ACID storage for active/uploaded datasets, management `decision_records`, and immutable `audit_logs`. In-memory DuckDB registers SQLite tables for analytical SQL queries while Pandas and SciPy perform statistical testing and decomposition. Avoiding external DuckDB extension downloads keeps the pipeline 100% reproducible and offline-safe.
- **Zero Hardcoded Conclusions in UI:** All KPIs, bridge steps, statistical p-values, confidence intervals, and `KEEP` / `CHANGE` / `STOP` recommendations are computed dynamically by `backend/app/analytics/` from the active `dataset_id`. Uploading a new CSV/Parquet dataset automatically recomputes every module and generates fresh initial proposals.
- **Recharts + Custom Waterfall Coordinates:** Recharts stacked bar charts with transparent `base` offsets and semantic color cells (`#0f1b33` baseline/total, `#047857` positive, `#b91c1c` negative, `#b45309` unexplained remainder) render an accessible, responsive bridge without heavy third-party chart wrappers.
- **Semantic Accessibility & Native Controls:** Sortable tables use `<button type="button">` inside `<th scope="col">` with `aria-sort` strictly on the active column header, `Intl.Collator` sorting, and `role="status"` announcements. Dataset import uses the native `<dialog>.showModal()` top-layer primitive.

## 2. Statistical Methodology Decisions
- **Two-Proportion Z-Tests & Wilson Score 95% CIs:** Used for binary conversion and 30-day retention comparisons in the onboarding RCT and referral channel analysis.
- **Chi-Square Randomization Balance Check:** Verifies country balance (`UK` vs `CA`) across control and treatment arms before trusting RCT lift.
- **Difference-in-Differences with HC1 Robust Standard Errors:** Estimates the September 1 European +15% price hike's causal effect on monthly cancellations, payment failures, and refunds relative to non-European control markets.
- **Welch's t-test:** Compares unequal-variance revenue per workspace between referred and non-referred signups.
