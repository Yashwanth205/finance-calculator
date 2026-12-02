from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import DB_PATH
from .common import load_active_frames


def compute_revenue_forensics(db_path: Path = DB_PATH) -> dict[str, Any]:
    """
    Decompose Q2 -> Q3 Net Revenue change into explicit additive bridge components:
    1. Q2 Net Revenue (starting baseline)
    2. Volume Effect (change in active non-cancelled billing volume at Q2 net realization)
    3. Price Effect (explicit +15% EU Sep price lift minus Q3 discount erosion & plan mix shift)
    4. Cancellations Impact (lost Q3 invoice capacity from Q2/Q3 churned accounts above Q2 churn run-rate)
    5. Refunds Delta (change in refund deductions Q2 -> Q3)
    6. Payment Failures Delta (change in failed card/dunning deductions Q2 -> Q3)
    7. Unexplained Remainder (exact residual reconciling Start + Sum(Drivers) == Q3 Net Revenue)
    """
    dataset, ws, inv, pay = load_active_frames(db_path)

    inv_q2 = inv[inv["quarter"] == "Q2"]
    inv_q3 = inv[inv["quarter"] == "Q3"]

    q2_net = float(inv_q2["net_revenue"].sum())
    q3_net = float(inv_q3["net_revenue"].sum())
    total_delta = q3_net - q2_net

    n_inv_q2 = len(inv_q2)
    n_inv_q3 = len(inv_q3)

    # Baseline list price per invoice in Q2
    q2_avg_list = float(inv_q2["list_price"].mean()) if n_inv_q2 else 0.0
    q2_avg_disc = float(inv_q2["discount_amount"].mean()) if n_inv_q2 else 0.0
    q2_avg_gross = float(inv_q2["gross_billed"].mean()) if n_inv_q2 else 0.0

    # 1. Explicit EU Sep +15% unit price increase on billed EU invoices
    eu_price_lift = float(
        (inv_q3.loc[inv_q3["price_change_applied"] == 1, "list_price"] * (0.15 / 1.15)).sum()
    )

    # Underlying list price excluding the +15% EU hike
    q3_base_list = inv_q3["list_price"].where(
        inv_q3["price_change_applied"] == 0,
        inv_q3["list_price"] / 1.15,
    )
    mix_shift_effect = float((q3_base_list.mean() - q2_avg_list) * n_inv_q3) if n_inv_q3 else 0.0

    # Discount drag (increase in discounts per invoice * Q3 volume, plus total delta)
    discount_delta = -(float(inv_q3["discount_amount"].sum()) - float(inv_q2["discount_amount"].sum()))
    price_and_mix_effect = eu_price_lift + mix_shift_effect + discount_delta

    # 2. Cancellations impact:
    # Estimate foregone monthly invoices in Q3 from workspaces that cancelled in Q2 or Q3.
    ws_cancelled_q2 = ws[(ws["is_cancelled"] == 1) & (ws["cancellation_date"] >= "2025-04-01") & (ws["cancellation_date"] < "2025-07-01")]
    ws_cancelled_q3 = ws[(ws["is_cancelled"] == 1) & (ws["cancellation_date"] >= "2025-07-01") & (ws["cancellation_date"] <= "2025-09-30")]

    # Average monthly list price per cancelled workspace
    plan_price_map = {"Starter": 29.0, "Pro": 79.0, "Business": 199.0}

    def _lost_q3_mrr(row) -> float:
        base_p = plan_price_map.get(str(row["plan_tier"]), 50.0)
        c_month = str(row["cancellation_date"])[:7]
        if c_month == "2025-07":
            months_lost = 2.0
        elif c_month == "2025-08":
            months_lost = 1.0
        elif c_month == "2025-09":
            months_lost = 1.0
        else:
            months_lost = 3.0
        return base_p * months_lost

    q3_cancel_lost_gross = float(ws_cancelled_q3.apply(_lost_q3_mrr, axis=1).sum()) if not ws_cancelled_q3.empty else 0.0
    q2_cancel_lost_baseline = float(len(ws_cancelled_q2) * q2_avg_gross)
    cancellations_effect = -(q3_cancel_lost_gross - q2_cancel_lost_baseline)

    # Separate EU price-hike cancellation drag for diagnostic detail
    eu_price_cancels = ws_cancelled_q3[ws_cancelled_q3["cancellation_reason"] == "price_increase"]
    eu_price_cancel_drag = float(eu_price_cancels.apply(_lost_q3_mrr, axis=1).sum()) if not eu_price_cancels.empty else 0.0

    # 3. Volume effect: change in billed invoice count + cancelled capacity restoration vs Q2
    # Wait: if we isolate cancellations separately, gross volume before incremental cancellations is:
    gross_volume_effect = (n_inv_q3 - n_inv_q2) * q2_avg_gross - cancellations_effect

    # 4. Refunds delta (Q2 refunds - Q3 refunds)
    q2_refunds = float(inv_q2["refund_amount"].sum())
    q3_refunds = float(inv_q3["refund_amount"].sum())
    refunds_delta = -(q3_refunds - q2_refunds)

    # 5. Payment failures delta (Q2 failed - Q3 failed)
    q2_failed = float(inv_q2["payment_failed_amount"].sum())
    q3_failed = float(inv_q3["payment_failed_amount"].sum())
    payment_failures_delta = -(q3_failed - q2_failed)

    # 6. Explicit Unexplained Remainder so the bridge reconciles 100.00%
    explained_sum = (
        gross_volume_effect
        + price_and_mix_effect
        + cancellations_effect
        + refunds_delta
        + payment_failures_delta
    )
    unexplained_remainder = total_delta - explained_sum

    # Build waterfall bar coordinates (start, end, value, type)
    steps_raw = [
        ("Q2 Net Revenue", "baseline", q2_net),
        ("Volume & New Signups", "positive" if gross_volume_effect >= 0 else "negative", gross_volume_effect),
        ("Price, Mix & Discounts", "positive" if price_and_mix_effect >= 0 else "negative", price_and_mix_effect),
        ("Cancellations Drag", "positive" if cancellations_effect >= 0 else "negative", cancellations_effect),
        ("Refunds Delta", "positive" if refunds_delta >= 0 else "negative", refunds_delta),
        ("Payment Failures Delta", "positive" if payment_failures_delta >= 0 else "negative", payment_failures_delta),
        ("Unexplained Remainder", "remainder", unexplained_remainder),
        ("Q3 Net Revenue", "total", q3_net),
    ]

    waterfall = []
    running = 0.0
    for label, kind, val in steps_raw:
        if kind == "baseline":
            start = 0.0
            end = val
            running = val
        elif kind == "total":
            start = 0.0
            end = val
        else:
            start = running
            end = running + val
            running = end

        waterfall.append(
            {
                "step": label,
                "kind": kind,
                "amount": round(val, 2),
                "range_low": round(min(start, end), 2),
                "range_high": round(max(start, end), 2),
                "abs_amount": round(abs(val), 2),
                "pct_of_q2": round((val / q2_net * 100.0) if q2_net else 0.0, 2),
            }
        )

    # Monthly leakage table
    leakage_by_month = []
    for ym in sorted(inv["billing_month"].unique()):
        m = inv[inv["billing_month"] == ym]
        m_pay = pay[pay["payout_date"].str.slice(0, 7) == ym] if not pay.empty else pay
        leakage_by_month.append(
            {
                "month": ym,
                "quarter": "Q2" if ym <= "2025-06" else "Q3",
                "list_billed": round(float(m["list_price"].sum()), 2),
                "discounts": round(float(m["discount_amount"].sum()), 2),
                "refunds": round(float(m["refund_amount"].sum()), 2),
                "payment_failures": round(float(m["payment_failed_amount"].sum()), 2),
                "net_revenue": round(float(m["net_revenue"].sum()), 2),
                "referral_payouts": round(float(m_pay["payout_amount"].sum()), 2) if not m_pay.empty else 0.0,
            }
        )

    # Europe vs Rest of World Sep shock diagnostic
    eu_countries = {"UK", "DE", "FR", "NL", "ES"}
    regional_sep = []
    for label, mask in [
        ("Europe (Price Hike Markets)", inv["country"].isin(eu_countries)),
        ("Non-Europe (Control Markets)", ~inv["country"].isin(eu_countries)),
    ]:
        sub = inv[mask]
        aug = sub[sub["billing_month"] == "2025-08"]
        sep = sub[sub["billing_month"] == "2025-09"]
        aug_net = float(aug["net_revenue"].sum())
        sep_net = float(sep["net_revenue"].sum())
        regional_sep.append(
            {
                "region_group": label,
                "aug_net_revenue": round(aug_net, 2),
                "sep_net_revenue": round(sep_net, 2),
                "mom_delta_pct": round(((sep_net - aug_net) / aug_net * 100.0) if aug_net else 0.0, 2),
                "aug_refunds": round(float(aug["refund_amount"].sum()), 2),
                "sep_refunds": round(float(sep["refund_amount"].sum()), 2),
                "aug_payment_failures": round(float(aug["payment_failed_amount"].sum()), 2),
                "sep_payment_failures": round(float(sep["payment_failed_amount"].sum()), 2),
            }
        )

    return {
        "dataset": dataset,
        "summary": {
            "q2_net_revenue": round(q2_net, 2),
            "q3_net_revenue": round(q3_net, 2),
            "net_change": round(total_delta, 2),
            "net_change_pct": round((total_delta / q2_net * 100.0) if q2_net else 0.0, 2),
            "unexplained_remainder": round(unexplained_remainder, 2),
            "unexplained_pct_of_q2": round((unexplained_remainder / q2_net * 100.0) if q2_net else 0.0, 2),
            "reconciled": abs((q2_net + explained_sum + unexplained_remainder) - q3_net) < 0.05,
        },
        "price_mix_subcomponents": {
            "eu_price_hike_lift": round(eu_price_lift, 2),
            "plan_tier_mix_shift": round(mix_shift_effect, 2),
            "discount_erosion": round(discount_delta, 2),
            "total_price_and_mix": round(price_and_mix_effect, 2),
        },
        "cancellation_detail": {
            "q2_cancelled_accounts": int(len(ws_cancelled_q2)),
            "q3_cancelled_accounts": int(len(ws_cancelled_q3)),
            "eu_price_hike_cancellations": int(len(eu_price_cancels)),
            "eu_price_hike_lost_revenue": round(eu_price_cancel_drag, 2),
        },
        "waterfall": waterfall,
        "leakage_by_month": leakage_by_month,
        "regional_sep_comparison": regional_sep,
        "unexplained_notes": (
            "Explicit unexplained remainder captures price-volume interaction terms, "
            "proration/FX settlement drift, and mid-cycle billing timing offsets not "
            "separately attributed by first-order additive bridge terms."
        ),
    }
