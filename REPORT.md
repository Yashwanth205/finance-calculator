# Executive Forensics & Decision Report (Synthetic Demonstration Data)

> **Data Classification Notice:** This report summarizes outputs computed on the **Synthetic SaaS Demonstration Dataset** (`ds_*`, `seed=20250930`). These figures illustrate how the analytical engine diagnoses the stated business problem and are **not actual company records**. Re-export a live report anytime from the Evidence & Decision Center (`GET /api/evidence/report/export`).

## 1. Headline Findings (Q2 vs Q3 2025)
- **Net Revenue:** `$941,792.34` (Q2) -> `$889,314.56` (Q3) | **`-5.57%`** (`-$52,477.78`)
- **Workspace Sign-ups:** `5,000` (Q2) -> `6,100` (Q3) | **`+22.00%`**
- **30-Day Retention:** `41.60%` (Q2) -> `52.72%` (Q3) | **`+11.12 pp`**

## 2. Why Revenue Fell Despite Higher Sign-ups and Retention
1. **European +15% Price Hike Shock (Sep 1):** While surviving EU invoices collected higher unit prices, September EU monthly cancellations jumped sharply (statistically significant Difference-in-Differences surge, `p < 0.0001`), alongside spikes in pro-rata refunds and card/SCA payment declines.
2. **Partner Referral Adverse Selection (Aug 1+):** Paying `$45` per raw workspace created generated over 1,300 low-intent sign-ups that converted to paid at a fraction of organic/outbound rates (`p < 0.0001`) and skewed heavily toward Starter plans with first-month promo discounts, yielding negative Q3 net contribution after payouts.
3. **Onboarding Retention vs Monetization Gap:** The randomized controlled trial (`UK` & `CA`) proved the new onboarding flow drove a large, statistically significant 30-day retention lift (`p < 0.001`), but did not automatically lift paid conversion—causing Q3 cohorts to retain in free workspaces without proportional revenue conversion.
4. **Explicit Unexplained Remainder:** `-$1,045.82` (`-0.11%` of Q2 net revenue) is explicitly isolated in the waterfall bridge for price-volume interaction and settlement timing variance.

## 3. Computed Initiative Verdicts
| Initiative | Verdict | Rationale |
| --- | --- | --- |
| **New Onboarding Flow** | **KEEP** | Proven RCT 30-day retention lift (`p < 0.001`); pair with in-app upgrade prompts to monetize retained free teams. |
| **European +15% Price Increase** | **CHANGE** | Roll back blanket hike on Starter/existing EU accounts; test targeted `+5%` on new Pro/Business with pre-billing SCA checks. |
| **Partner Referral Programme** | **STOP** (or Restructure) | Stop paying per-signup bounties immediately; if retained, convert to a qualified 60-day paid-retention bounty model. |
