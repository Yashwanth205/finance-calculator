# Data Schema & Import Contract

All analytics run identically on either the **Synthetic Demonstration Dataset** (`data/synthetic/`) or **Imported CSV / Parquet Files** uploaded via the UI (`Import CSV / Parquet`) or `POST /api/datasets/import`.

## Required Tables

### 1. `workspaces` (`.csv` or `.parquet`)
Required columns:
- `workspace_id` (string)
- `signup_date` (ISO `YYYY-MM-DD`)
- `quarter` (`Q1`, `Q2`, `Q3`, ...)
- `country` (ISO country code, e.g., `US`, `UK`, `DE`, `FR`)
- `region` (`North America`, `Europe`, `APAC`, ...)
- `acquisition_channel` (`organic`, `paid_search`, `partner_referral`, `outbound`)
- `onboarding_variant` (`legacy`, `new_flow`)
- `retained_30d` (`0` or `1`)
- `converted_paid` (`0` or `1`)
- `plan_tier` (`Starter`, `Pro`, `Business`)
- `is_cancelled` (`0` or `1`)

Optional columns: `partner_id`, `in_onboarding_experiment`, `experiment_cohort`, `cancellation_date`, `cancellation_reason`.

### 2. `invoices` (`.csv` or `.parquet`)
Required columns:
- `invoice_id` (string)
- `workspace_id` (string)
- `billing_date` (ISO `YYYY-MM-DD`)
- `billing_month` (`YYYY-MM`)
- `quarter` (`Q2`, `Q3`, ...)
- `country`, `region`, `plan_tier`
- `list_price`, `discount_amount`, `gross_billed`, `refund_amount`, `payment_failed_amount`, `net_revenue` (numeric)
- `status` (`paid`, `refunded`, `failed`)

Optional columns: `is_renewal`, `price_change_applied`.

### 3. `referral_payouts` (`.csv` or `.parquet`, optional)
Required columns: `payout_id`, `workspace_id`, `partner_id`, `payout_date`, `payout_amount`, `status`.
