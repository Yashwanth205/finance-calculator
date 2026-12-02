from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ..config import DB_PATH
from .common import load_active_frames


MILESTONES = {
    "2025-06": "Onboarding A/B Test (UK & CA)",
    "2025-07": "Global Onboarding Rollout (Jul 15)",
    "2025-08": "Partner Referral Launch (Aug 1)",
    "2025-09": "EU +15% Price Hike (Sep 1)",
}


def compute_executive_overview(db_path: Path = DB_PATH) -> dict[str, Any]:
    dataset, ws, inv, pay = load_active_frames(db_path)

    inv_q2 = inv[inv["quarter"] == "Q2"]
    inv_q3 = inv[inv["quarter"] == "Q3"]
    ws_q2 = ws[ws["quarter"] == "Q2"]
    ws_q3 = ws[ws["quarter"] == "Q3"]

    rev_q2 = float(inv_q2["net_revenue"].sum())
    rev_q3 = float(inv_q3["net_revenue"].sum())
    rev_delta_abs = rev_q3 - rev_q2
    rev_delta_pct = (rev_delta_abs / rev_q2 * 100.0) if rev_q2 else 0.0

    gross_q2 = float(inv_q2["gross_billed"].sum())
    gross_q3 = float(inv_q3["gross_billed"].sum())

    signups_q2 = int(len(ws_q2))
    signups_q3 = int(len(ws_q3))
    signups_delta_abs = signups_q3 - signups_q2
    signups_delta_pct = (signups_delta_abs / signups_q2 * 100.0) if signups_q2 else 0.0

    ret_q2 = float(ws_q2["retained_30d"].mean() * 100.0) if len(ws_q2) else 0.0
    ret_q3 = float(ws_q3["retained_30d"].mean() * 100.0) if len(ws_q3) else 0.0
    ret_delta_pp = ret_q3 - ret_q2

    conv_q2 = float(ws_q2["converted_paid"].mean() * 100.0) if len(ws_q2) else 0.0
    conv_q3 = float(ws_q3["converted_paid"].mean() * 100.0) if len(ws_q3) else 0.0
    conv_delta_pp = conv_q3 - conv_q2

    paying_ws_q2 = int(inv_q2["workspace_id"].nunique())
    paying_ws_q3 = int(inv_q3["workspace_id"].nunique())

    arpa_q2 = rev_q2 / paying_ws_q2 if paying_ws_q2 else 0.0
    arpa_q3 = rev_q3 / paying_ws_q3 if paying_ws_q3 else 0.0
    arpa_delta_pct = ((arpa_q3 - arpa_q2) / arpa_q2 * 100.0) if arpa_q2 else 0.0

    pay_q2 = float(pay[pay["payout_date"] < "2025-07-01"]["payout_amount"].sum()) if not pay.empty else 0.0
    pay_q3 = float(pay[pay["payout_date"] >= "2025-07-01"]["payout_amount"].sum()) if not pay.empty else 0.0

    net_contrib_q2 = rev_q2 - pay_q2
    net_contrib_q3 = rev_q3 - pay_q3
    net_contrib_delta_pct = ((net_contrib_q3 - net_contrib_q2) / net_contrib_q2 * 100.0) if net_contrib_q2 else 0.0

    # Monthly series across Q2 & Q3
    ws_copy = ws.copy()
    ws_copy["signup_month"] = ws_copy["signup_date"].str.slice(0, 7)

    months = sorted(set(inv["billing_month"].dropna().unique()) | set(ws_copy["signup_month"].dropna().unique()))
    months = [m for m in months if m >= "2025-04"]

    monthly_series = []
    for ym in months:
        m_inv = inv[inv["billing_month"] == ym]
        m_ws = ws_copy[ws_copy["signup_month"] == ym]
        m_pay = pay[pay["payout_date"].str.slice(0, 7) == ym] if not pay.empty else pd.DataFrame()
        m_cancel = ws_copy[ws_copy["cancellation_date"].fillna("").str.slice(0, 7) == ym]

        net_r = float(m_inv["net_revenue"].sum())
        payout_r = float(m_pay["payout_amount"].sum()) if not m_pay.empty else 0.0
        monthly_series.append(
            {
                "month": ym,
                "quarter": "Q2" if ym <= "2025-06" else "Q3",
                "net_revenue": round(net_r, 2),
                "gross_billed": round(float(m_inv["gross_billed"].sum()), 2),
                "discounts": round(float(m_inv["discount_amount"].sum()), 2),
                "refunds": round(float(m_inv["refund_amount"].sum()), 2),
                "payment_failures": round(float(m_inv["payment_failed_amount"].sum()), 2),
                "referral_payouts": round(payout_r, 2),
                "net_contribution": round(net_r - payout_r, 2),
                "signups": int(len(m_ws)),
                "retention_30d_pct": round(float(m_ws["retained_30d"].mean() * 100.0), 2) if len(m_ws) else 0.0,
                "paid_conversion_pct": round(float(m_ws["converted_paid"].mean() * 100.0), 2) if len(m_ws) else 0.0,
                "paying_workspaces": int(m_inv["workspace_id"].nunique()),
                "cancellations": int(len(m_cancel)),
                "milestone": MILESTONES.get(ym),
            }
        )

    quarterly_comparison = [
        {
            "quarter": "Q2 2025",
            "net_revenue": round(rev_q2, 2),
            "gross_billed": round(gross_q2, 2),
            "referral_payouts": round(pay_q2, 2),
            "net_contribution": round(net_contrib_q2, 2),
            "signups": signups_q2,
            "retention_30d_pct": round(ret_q2, 2),
            "paid_conversion_pct": round(conv_q2, 2),
        },
        {
            "quarter": "Q3 2025",
            "net_revenue": round(rev_q3, 2),
            "gross_billed": round(gross_q3, 2),
            "referral_payouts": round(pay_q3, 2),
            "net_contribution": round(net_contrib_q3, 2),
            "signups": signups_q3,
            "retention_30d_pct": round(ret_q3, 2),
            "paid_conversion_pct": round(conv_q3, 2),
        },
    ]

    return {
        "dataset": dataset,
        "kpis": {
            "net_revenue": {
                "q2": round(rev_q2, 2),
                "q3": round(rev_q3, 2),
                "delta_abs": round(rev_delta_abs, 2),
                "delta_pct": round(rev_delta_pct, 2),
            },
            "signups": {
                "q2": signups_q2,
                "q3": signups_q3,
                "delta_abs": signups_delta_abs,
                "delta_pct": round(signups_delta_pct, 2),
            },
            "retention_30d_pct": {
                "q2": round(ret_q2, 2),
                "q3": round(ret_q3, 2),
                "delta_pp": round(ret_delta_pp, 2),
            },
            "paid_conversion_pct": {
                "q2": round(conv_q2, 2),
                "q3": round(conv_q3, 2),
                "delta_pp": round(conv_delta_pp, 2),
            },
            "quarterly_arpa": {
                "q2": round(arpa_q2, 2),
                "q3": round(arpa_q3, 2),
                "delta_pct": round(arpa_delta_pct, 2),
            },
            "net_contribution": {
                "q2": round(net_contrib_q2, 2),
                "q3": round(net_contrib_q3, 2),
                "payouts_q3": round(pay_q3, 2),
                "delta_pct": round(net_contrib_delta_pct, 2),
            },
        },
        "quarterly_comparison": quarterly_comparison,
        "monthly_series": monthly_series,
    }
