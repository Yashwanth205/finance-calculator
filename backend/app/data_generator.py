from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from .config import SYNTHETIC_DATA_DIR
from .database import record_audit_event


COUNTRIES = [
    ("US", "North America", 0.30),
    ("UK", "Europe", 0.15),
    ("CA", "North America", 0.08),
    ("DE", "Europe", 0.15),
    ("FR", "Europe", 0.12),
    ("NL", "Europe", 0.08),
    ("ES", "Europe", 0.07),
    ("AU", "APAC", 0.05),
]

EUROPE_COUNTRIES = {"UK", "DE", "FR", "NL", "ES"}
TEST_COUNTRIES = {"UK", "CA"}

PLAN_PRICES = {
    "Starter": 29.0,
    "Pro": 79.0,
    "Business": 199.0,
}

Q2_MONTHS = ["2025-04", "2025-05", "2025-06"]
Q3_MONTHS = ["2025-07", "2025-08", "2025-09"]
ALL_MONTHS = Q2_MONTHS + Q3_MONTHS


def _month_start(ym: str) -> date:
    y, m = map(int, ym.split("-"))
    return date(y, m, 1)


def _month_days(ym: str) -> int:
    y, m = map(int, ym.split("-"))
    if m == 12:
        nxt = date(y + 1, 1, 1)
    else:
        nxt = date(y, m + 1, 1)
    return (nxt - date(y, m, 1)).days


def _quarter_for_month(ym: str) -> str:
    m = int(ym.split("-")[1])
    if m in (4, 5, 6):
        return "Q2"
    if m in (7, 8, 9):
        return "Q3"
    return "Q1"


def generate_synthetic_demo_frames(seed: int = 20250930) -> dict[str, pd.DataFrame]:
    """
    Generate clearly labelled synthetic SaaS demonstration data modeling:
    - Q2 (Apr-Jun 2025) vs Q3 (Jul-Sep 2025)
    - Net revenue contracts ~6.0% in Q3 vs Q2
    - Sign-ups grow +22.0% in Q3 (5,000 -> 6,100), boosted by Aug 1 Partner Referral programme
    - 30-day workspace retention rises from ~41% (Q2) to ~52% (Q3) driven by the new onboarding flow
    - Revenue contraction stems from:
        (a) Sep 1 +15% European price hike triggering sharp EU cancellations, refunds, and card declines
        (b) Partner referral mix skewing to low-converting Starter workspaces with promo discounts & $45 bounties
        (c) Broader Q3 plan mix shift (fewer Business upgrades, higher promotional discounting, elevated Q3 dunning failures)
    """
    rng = np.random.default_rng(seed)

    country_codes = [c[0] for c in COUNTRIES]
    country_regions = {c[0]: c[1] for c in COUNTRIES}
    country_weights = np.array([c[2] for c in COUNTRIES])
    country_weights = country_weights / country_weights.sum()

    workspaces_rows: list[dict] = []
    invoices_rows: list[dict] = []
    payouts_rows: list[dict] = []

    ws_counter = 1
    inv_counter = 1
    pay_counter = 1

    # 1. Established active base entering Q2 (3,200 paying workspaces from prior quarters)
    for _ in range(3200):
        ws_id = f"ws_{ws_counter:05d}"
        ws_counter += 1
        country = str(rng.choice(country_codes, p=country_weights))
        region = country_regions[country]
        signup_dt = date(2025, 1, 1) + timedelta(days=int(rng.integers(0, 89)))
        channel = str(rng.choice(["organic", "paid_search", "outbound"], p=[0.50, 0.30, 0.20]))
        plan = str(rng.choice(["Starter", "Pro", "Business"], p=[0.35, 0.45, 0.20]))
        list_price = PLAN_PRICES[plan]

        workspaces_rows.append(
            {
                "workspace_id": ws_id,
                "signup_date": signup_dt.isoformat(),
                "quarter": "Q1",
                "country": country,
                "region": region,
                "acquisition_channel": channel,
                "partner_id": None,
                "onboarding_variant": "legacy",
                "in_onboarding_experiment": 0,
                "experiment_cohort": None,
                "retained_30d": 1,
                "converted_paid": 1,
                "plan_tier": plan,
                "is_cancelled": 0,
                "cancellation_date": None,
                "cancellation_reason": None,
            }
        )
        ws_ref = workspaces_rows[-1]

        active = True
        for ym in ALL_MONTHS:
            if not active:
                break
            qtr = _quarter_for_month(ym)
            is_eu_sep = country in EUROPE_COUNTRIES and ym == "2025-09"

            if is_eu_sep:
                churn_prob = 0.228 if plan in ("Starter", "Pro") else 0.140
            elif qtr == "Q3":
                churn_prob = 0.074 if plan == "Starter" else (0.055 if plan == "Pro" else 0.034)
            else:
                churn_prob = 0.036 if plan == "Starter" else (0.025 if plan == "Pro" else 0.016)

            if rng.random() < churn_prob:
                cancel_day = int(rng.integers(1, _month_days(ym) + 1))
                cancel_dt = _month_start(ym) + timedelta(days=cancel_day - 1)
                ws_ref["is_cancelled"] = 1
                ws_ref["cancellation_date"] = cancel_dt.isoformat()
                if is_eu_sep and rng.random() < 0.78:
                    ws_ref["cancellation_reason"] = "price_increase"
                else:
                    ws_ref["cancellation_reason"] = str(
                        rng.choice(
                            ["low_adoption", "competitor", "missing_features", "payment_failure"],
                            p=[0.34, 0.26, 0.20, 0.20],
                        )
                    )
                active = False

                # Pro-rata refund on Sep EU cancellations reacting to price hike
                if is_eu_sep and rng.random() < 0.48:
                    billed_price = round(list_price * 1.15, 2)
                    refund_amt = round(billed_price * float(rng.uniform(0.65, 1.0)), 2)
                    net_rev = round(max(0.0, billed_price - refund_amt), 2)
                    invoices_rows.append(
                        {
                            "invoice_id": f"inv_{inv_counter:06d}",
                            "workspace_id": ws_id,
                            "billing_date": f"{ym}-{int(rng.integers(1, 14)):02d}",
                            "billing_month": ym,
                            "quarter": qtr,
                            "country": country,
                            "region": region,
                            "plan_tier": plan,
                            "list_price": billed_price,
                            "discount_amount": 0.0,
                            "gross_billed": billed_price,
                            "refund_amount": refund_amt,
                            "payment_failed_amount": 0.0,
                            "net_revenue": net_rev,
                            "status": "refunded",
                            "is_renewal": 1,
                            "price_change_applied": 1,
                        }
                    )
                    inv_counter += 1
                continue

            price_mult = 1.15 if is_eu_sep else 1.0
            billed_price = round(list_price * price_mult, 2)
            discount = round(billed_price * 0.15, 2) if (qtr == "Q3" and not is_eu_sep and rng.random() < 0.22) else 0.0
            gross = round(billed_price - discount, 2)

            fail_prob = 0.095 if is_eu_sep else (0.042 if qtr == "Q3" else 0.015)
            refund_prob = 0.048 if is_eu_sep else (0.020 if qtr == "Q3" else 0.008)

            failed_amt = 0.0
            refund_amt = 0.0
            status = "paid"
            if rng.random() < fail_prob:
                failed_amt = gross
                status = "failed"
            elif rng.random() < refund_prob:
                refund_amt = round(gross * float(rng.uniform(0.5, 0.95)), 2)
                status = "refunded"

            # Small unattributed FX/proration residual in Q3 so bridge explicitly accounts for remainder
            timing_drift = round(float(rng.uniform(-0.85, -0.15)), 2) if (qtr == "Q3" and status == "paid" and rng.random() < 0.30) else 0.0
            net_rev = round(max(0.0, gross - refund_amt - failed_amt + timing_drift), 2)

            b_day = min(int(signup_dt.day), _month_days(ym))
            invoices_rows.append(
                {
                    "invoice_id": f"inv_{inv_counter:06d}",
                    "workspace_id": ws_id,
                    "billing_date": f"{ym}-{b_day:02d}",
                    "billing_month": ym,
                    "quarter": qtr,
                    "country": country,
                    "region": region,
                    "plan_tier": plan,
                    "list_price": billed_price,
                    "discount_amount": discount,
                    "gross_billed": gross,
                    "refund_amount": refund_amt,
                    "payment_failed_amount": failed_amt,
                    "net_revenue": net_rev,
                    "status": status,
                    "is_renewal": 1,
                    "price_change_applied": 1 if is_eu_sep else 0,
                }
            )
            inv_counter += 1

    # 2. Q2 & Q3 New Sign-ups (5,000 in Q2, 6,100 in Q3 -> +22.0% growth)
    monthly_signups = {
        "2025-04": 1620,
        "2025-05": 1680,
        "2025-06": 1700,  # Q2 = 5,000
        "2025-07": 1780,
        "2025-08": 2120,  # Partner Referral launched Aug 1
        "2025-09": 2200,  # Q3 = 6,100 (+22.0%)
    }

    for ym, count in monthly_signups.items():
        qtr = _quarter_for_month(ym)
        days_in_m = _month_days(ym)
        for _ in range(count):
            ws_id = f"ws_{ws_counter:05d}"
            ws_counter += 1
            s_day = int(rng.integers(1, days_in_m + 1))
            signup_dt = _month_start(ym) + timedelta(days=s_day - 1)
            country = str(rng.choice(country_codes, p=country_weights))
            region = country_regions[country]

            if signup_dt >= date(2025, 8, 1):
                channel = str(
                    rng.choice(
                        ["organic", "paid_search", "partner_referral", "outbound"],
                        p=[0.33, 0.24, 0.31, 0.12],
                    )
                )
            else:
                channel = str(
                    rng.choice(
                        ["organic", "paid_search", "outbound"],
                        p=[0.48, 0.35, 0.17],
                    )
                )

            partner_id = f"ptr_{int(rng.integers(1, 25)):03d}" if channel == "partner_referral" else None

            # Randomized onboarding A/B test in UK & CA (June 10 - July 14), then 100% global rollout Jul 15+
            in_exp = 0
            cohort = None
            if date(2025, 6, 10) <= signup_dt <= date(2025, 7, 14) and country in TEST_COUNTRIES:
                in_exp = 1
                cohort = "treatment" if rng.random() < 0.50 else "control"
                onboarding = "new_flow" if cohort == "treatment" else "legacy"
            elif signup_dt >= date(2025, 7, 15):
                onboarding = "new_flow"
            else:
                onboarding = "legacy"

            # 30-day workspace retention: ~41% in Q2, ~52% in Q3
            if onboarding == "new_flow":
                ret_prob = 0.455 if channel == "partner_referral" else 0.580
            else:
                ret_prob = 0.405

            retained_30d = 1 if rng.random() < ret_prob else 0

            # Paid conversion dynamics:
            # Partner referrals mostly stay free / low-converting Starter (5.5% converted)
            # Q2 had strong paid conversion (34% of retained) & richer Pro/Business mix
            # Q3 non-referral retained workspaces converted at 19.5% (longer free usage in new onboarding + Starter-heavy mix)
            if channel == "partner_referral":
                conv_prob = 0.072 if retained_30d else 0.015
                plan = str(rng.choice(["Starter", "Pro", "Business"], p=[0.84, 0.14, 0.02]))
            elif qtr == "Q2":
                conv_prob = 0.34 if retained_30d else 0.11
                plan = str(rng.choice(["Starter", "Pro", "Business"], p=[0.36, 0.44, 0.20]))
            else:
                conv_prob = 0.195 if retained_30d else 0.055
                plan = str(rng.choice(["Starter", "Pro", "Business"], p=[0.58, 0.34, 0.08]))

            converted_paid = 1 if rng.random() < conv_prob else 0
            list_price = PLAN_PRICES[plan]

            workspaces_rows.append(
                {
                    "workspace_id": ws_id,
                    "signup_date": signup_dt.isoformat(),
                    "quarter": qtr,
                    "country": country,
                    "region": region,
                    "acquisition_channel": channel,
                    "partner_id": partner_id,
                    "onboarding_variant": onboarding,
                    "in_onboarding_experiment": in_exp,
                    "experiment_cohort": cohort,
                    "retained_30d": retained_30d,
                    "converted_paid": converted_paid,
                    "plan_tier": plan,
                    "is_cancelled": 0,
                    "cancellation_date": None,
                    "cancellation_reason": None,
                }
            )
            ws_ref = workspaces_rows[-1]

            # Partner referral payout: $45 bounty paid for every new workspace created via partner link
            if channel == "partner_referral":
                payouts_rows.append(
                    {
                        "payout_id": f"pay_{pay_counter:06d}",
                        "workspace_id": ws_id,
                        "partner_id": partner_id,
                        "payout_date": signup_dt.isoformat(),
                        "payout_amount": 45.0,
                        "status": "paid",
                    }
                )
                pay_counter += 1

            if not converted_paid:
                continue

            start_idx = ALL_MONTHS.index(ym)
            active = True
            for idx in range(start_idx, len(ALL_MONTHS)):
                if not active:
                    break
                b_ym = ALL_MONTHS[idx]
                b_qtr = _quarter_for_month(b_ym)
                is_first_bill = idx == start_idx
                is_eu_sep = country in EUROPE_COUNTRIES and b_ym == "2025-09"

                if not is_first_bill:
                    churn_p = 0.21 if is_eu_sep else (0.14 if channel == "partner_referral" else (0.085 if b_qtr == "Q3" else 0.040))
                    if rng.random() < churn_p:
                        c_day = int(rng.integers(1, _month_days(b_ym) + 1))
                        c_dt = _month_start(b_ym) + timedelta(days=c_day - 1)
                        ws_ref["is_cancelled"] = 1
                        ws_ref["cancellation_date"] = c_dt.isoformat()
                        ws_ref["cancellation_reason"] = (
                            "price_increase"
                            if (is_eu_sep and rng.random() < 0.75)
                            else str(rng.choice(["low_adoption", "competitor", "payment_failure"], p=[0.45, 0.30, 0.25]))
                        )
                        active = False
                        continue

                price_mult = 1.15 if is_eu_sep else 1.0
                billed_price = round(list_price * price_mult, 2)
                discount = 0.0
                if is_first_bill and channel == "partner_referral":
                    discount = round(billed_price * 0.30, 2)
                elif b_qtr == "Q3" and rng.random() < 0.28:
                    discount = round(billed_price * 0.15, 2)

                gross = round(billed_price - discount, 2)
                fail_p = 0.088 if is_eu_sep else (0.044 if b_qtr == "Q3" else 0.014)
                refund_p = 0.044 if is_eu_sep else (0.022 if b_qtr == "Q3" else 0.008)

                failed_amt = 0.0
                refund_amt = 0.0
                status = "paid"
                if rng.random() < fail_p:
                    failed_amt = gross
                    status = "failed"
                elif rng.random() < refund_p:
                    refund_amt = round(gross * float(rng.uniform(0.5, 1.0)), 2)
                    status = "refunded"

                net_rev = round(max(0.0, gross - refund_amt - failed_amt), 2)
                b_day = min(s_day, _month_days(b_ym))
                invoices_rows.append(
                    {
                        "invoice_id": f"inv_{inv_counter:06d}",
                        "workspace_id": ws_id,
                        "billing_date": f"{b_ym}-{b_day:02d}",
                        "billing_month": b_ym,
                        "quarter": b_qtr,
                        "country": country,
                        "region": region,
                        "plan_tier": plan,
                        "list_price": billed_price,
                        "discount_amount": discount,
                        "gross_billed": gross,
                        "refund_amount": refund_amt,
                        "payment_failed_amount": failed_amt,
                        "net_revenue": net_rev,
                        "status": status,
                        "is_renewal": 0 if is_first_bill else 1,
                        "price_change_applied": 1 if is_eu_sep else 0,
                    }
                )
                inv_counter += 1

    return {
        "workspaces": pd.DataFrame(workspaces_rows),
        "invoices": pd.DataFrame(invoices_rows),
        "referral_payouts": pd.DataFrame(payouts_rows),
    }


def export_synthetic_files(frames: dict[str, pd.DataFrame], output_dir: Path = SYNTHETIC_DATA_DIR) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, df in frames.items():
        df.to_csv(output_dir / f"{name}.csv", index=False)
        df.to_parquet(output_dir / f"{name}.parquet", index=False)


def load_frames_into_sqlite(
    conn: sqlite3.Connection,
    frames: dict[str, pd.DataFrame],
    name: str,
    source_type: str,
    is_synthetic: bool,
    notes: str,
    actor: str = "system",
) -> str:
    dataset_id = f"ds_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()

    conn.execute("UPDATE datasets SET is_active = 0 WHERE is_active = 1")

    row_counts = {k: int(len(v)) for k, v in frames.items()}
    conn.execute(
        """
        INSERT INTO datasets (dataset_id, name, source_type, is_synthetic, created_at, notes, row_counts_json, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (dataset_id, name, source_type, 1 if is_synthetic else 0, now, notes, json.dumps(row_counts)),
    )

    for table_name in ("workspaces", "invoices", "referral_payouts"):
        df = frames[table_name].copy()
        df["dataset_id"] = dataset_id
        cols = list(df.columns)
        placeholders = ", ".join("?" for _ in cols)
        col_list = ", ".join(cols)
        records = [
            tuple(None if pd.isna(val) else (val.item() if hasattr(val, "item") else val) for val in row)
            for row in df.itertuples(index=False, name=None)
        ]
        conn.executemany(
            f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders})",
            records,
        )

    record_audit_event(
        conn,
        event_type="dataset_loaded",
        summary=f"Loaded dataset '{name}' ({source_type})",
        details={"dataset_id": dataset_id, "is_synthetic": is_synthetic, "row_counts": row_counts},
        dataset_id=dataset_id,
        actor=actor,
    )
    return dataset_id


def ensure_synthetic_demo_seeded(conn: sqlite3.Connection) -> str:
    existing = conn.execute(
        "SELECT dataset_id FROM datasets WHERE is_active = 1 LIMIT 1"
    ).fetchone()
    if existing:
        return str(existing["dataset_id"])

    frames = generate_synthetic_demo_frames()
    export_synthetic_files(frames)
    return load_frames_into_sqlite(
        conn,
        frames,
        name="Synthetic SaaS Demo (Q2–Q3 2025)",
        source_type="synthetic_demo",
        is_synthetic=True,
        notes=(
            "Clearly labelled synthetic demonstration dataset created locally to model the Q2->Q3 "
            "SaaS business scenario (-6% revenue, +22% sign-ups, 41%->52% 30-day retention). "
            "Not actual company records."
        ),
        actor="system_seed",
    )
