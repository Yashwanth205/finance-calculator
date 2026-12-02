# Problem Understanding & Analytical Framing

## 1. Business Paradox
Management observed three seemingly contradictory signals between Q2 and Q3:
1. **Top-of-funnel growth:** Workspace sign-ups rose **+22%**.
2. **Early engagement improvement:** 30-day workspace retention increased from **~41% to ~52%**.
3. **Revenue contraction:** Net revenue fell **~6%** quarter-over-quarter.

At the same time, three strategic initiatives were introduced without isolated revenue attribution:
1. **New Onboarding Flow:** Randomized A/B test in two countries (`UK`, `CA`), then rolled out globally.
2. **European +15% Price Increase:** Effective September 1 across European markets.
3. **Partner Referral Programme:** Launched August 1, paying partners a bounty per new workspace created.

## 2. Analytical Principles Enforced
- **No fabricated real findings:** Because no production company dataset was provided, the repository generates a **synthetic demonstration dataset** (`seed=20250930`) clearly marked across the UI, API responses, and exported reports. Real `.csv`/`.parquet` company exports can replace the active dataset at runtime.
- **Separation of causation vs correlation:**
  - The onboarding flow is evaluated primarily on the **randomized control vs treatment experiment** (`UK` & `CA`) before reviewing confounded global Q3 post-rollout retention.
  - The European price hike is evaluated via **2x2 Difference-in-Differences** (Europe vs Non-Europe, Jul–Aug Pre vs Sep Post) with HC1 robust standard errors, rather than naive before/after comparisons.
  - Partner referrals are evaluated on **paid conversion, 30-day retention, Welch's t-test on net revenue per workspace, and net contribution after bounty payouts**—not vanity sign-up count.
- **Exact bridge reconciliation:** The Q2 -> Q3 Revenue Bridge includes an explicit **Unexplained Remainder** (`Q3 Net - (Q2 Net + Sum(Attributed Drivers))`) so residual interaction/FX/timing variance is never silently absorbed into driver buckets.
- **Modeled vs Observed separation:** Scenario Simulator outputs are strictly tagged `MODELED_ESTIMATE` and contrasted alongside `OBSERVED_BASELINE` metrics.
