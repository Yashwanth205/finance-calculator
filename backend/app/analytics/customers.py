from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ..config import DB_PATH
from .common import load_active_frames


def compute_customer_intelligence(db_path: Path = DB_PATH) -> dict[str, Any]:
    dataset, ws, inv, pay = load_active_frames(db_path)

    # 1. Country analysis (Q2 vs Q3)
    countries = sorted(ws["country"].unique())
    by_country = []
    for c in countries:
        w_c = ws[ws["country"] == c]
        i_c = inv[inv["country"] == c]
        w_q2 = w_c[w_c["quarter"] == "Q2"]
        w_q3 = w_c[w_c["quarter"] == "Q3"]
        i_q2 = i_c[i_c["quarter"] == "Q2"]
        i_q3 = i_c[i_c["quarter"] == "Q3"]

        rev_q2 = float(i_q2["net_revenue"].sum())
        rev_q3 = float(i_q3["net_revenue"].sum())
        paid_total = int((w_c["converted_paid"] == 1).sum())
        cancelled_total = int((w_c["is_cancelled"] == 1).sum())

        by_country.append(
            {
                "country": c,
                "region": str(w_c["region"].iloc[0]) if len(w_c) else "",
                "signups_q2": int(len(w_q2)),
                "signups_q3": int(len(w_q3)),
                "retention_30d_q2_pct": round(float(w_q2["retained_30d"].mean() * 100.0), 2) if len(w_q2) else 0.0,
                "retention_30d_q3_pct": round(float(w_q3["retained_30d"].mean() * 100.0), 2) if len(w_q3) else 0.0,
                "net_revenue_q2": round(rev_q2, 2),
                "net_revenue_q3": round(rev_q3, 2),
                "revenue_delta_pct": round(((rev_q3 - rev_q2) / rev_q2 * 100.0) if rev_q2 else 0.0, 2),
                "cancellation_rate_pct": round((cancelled_total / paid_total * 100.0) if paid_total else 0.0, 2),
                "refund_rate_pct": round(
                    (float(i_q3["refund_amount"].sum()) / float(i_q3["gross_billed"].sum()) * 100.0)
                    if float(i_q3["gross_billed"].sum()) else 0.0,
                    2,
                ),
                "failure_rate_pct": round(
                    (float(i_q3["payment_failed_amount"].sum()) / float(i_q3["gross_billed"].sum()) * 100.0)
                    if float(i_q3["gross_billed"].sum()) else 0.0,
                    2,
                ),
            }
        )
    by_country.sort(key=lambda r: r["net_revenue_q3"], reverse=True)

    # 2. Plan tier analysis
    by_plan = []
    for plan in ["Starter", "Pro", "Business"]:
        w_p = ws[ws["plan_tier"] == plan]
        i_p = inv[inv["plan_tier"] == plan]
        w_q2 = w_p[w_p["quarter"] == "Q2"]
        w_q3 = w_p[w_p["quarter"] == "Q3"]
        i_q2 = i_p[i_p["quarter"] == "Q2"]
        i_q3 = i_p[i_p["quarter"] == "Q3"]
        rev_q2 = float(i_q2["net_revenue"].sum())
        rev_q3 = float(i_q3["net_revenue"].sum())
        paid_total = int((w_p["converted_paid"] == 1).sum())
        cancelled_total = int((w_p["is_cancelled"] == 1).sum())

        by_plan.append(
            {
                "plan_tier": plan,
                "workspaces_q2": int(len(w_q2)),
                "workspaces_q3": int(len(w_q3)),
                "net_revenue_q2": round(rev_q2, 2),
                "net_revenue_q3": round(rev_q3, 2),
                "revenue_delta_pct": round(((rev_q3 - rev_q2) / rev_q2 * 100.0) if rev_q2 else 0.0, 2),
                "retention_30d_q3_pct": round(float(w_q3["retained_30d"].mean() * 100.0), 2) if len(w_q3) else 0.0,
                "cancellation_rate_pct": round((cancelled_total / paid_total * 100.0) if paid_total else 0.0, 2),
                "q3_arpa": round(rev_q3 / max(1, int(i_q3["workspace_id"].nunique())), 2),
            }
        )

    # 3. Acquisition channel / customer segment comparison
    inv_ws = inv.merge(
        ws[["workspace_id", "acquisition_channel"]],
        on="workspace_id",
        how="left",
    )
    pay_ws = (
        pay.groupby("workspace_id")["payout_amount"].sum().reset_index()
        if not pay.empty
        else pd.DataFrame(columns=["workspace_id", "payout_amount"])
    )

    by_channel = []
    for ch in sorted(ws["acquisition_channel"].unique()):
        w_ch = ws[ws["acquisition_channel"] == ch]
        i_ch = inv_ws[inv_ws["acquisition_channel"] == ch]
        p_ch = w_ch.merge(pay_ws, on="workspace_id", how="left")
        payout_sum = float(p_ch["payout_amount"].fillna(0.0).sum())
        rev_total = float(i_ch["net_revenue"].sum())
        n_ws = len(w_ch)
        paid_ws = int((w_ch["converted_paid"] == 1).sum())
        cancelled_ws = int((w_ch["is_cancelled"] == 1).sum())

        by_channel.append(
            {
                "channel": ch,
                "workspaces": n_ws,
                "retention_30d_pct": round(float(w_ch["retained_30d"].mean() * 100.0), 2) if n_ws else 0.0,
                "paid_conversion_pct": round((paid_ws / n_ws * 100.0) if n_ws else 0.0, 2),
                "cancellation_rate_pct": round((cancelled_ws / paid_ws * 100.0) if paid_ws else 0.0, 2),
                "net_revenue": round(rev_total, 2),
                "payout_cost": round(payout_sum, 2),
                "net_contribution": round(rev_total - payout_sum, 2),
                "revenue_per_signup": round((rev_total / n_ws) if n_ws else 0.0, 2),
            }
        )
    by_channel.sort(key=lambda r: r["net_contribution"], reverse=True)

    # 4. Cancellation reasons by quarter
    cancelled = ws[ws["is_cancelled"] == 1].copy()
    cancelled["cancel_quarter"] = cancelled["cancellation_date"].fillna("").apply(
        lambda d: "Q2" if "2025-04-01" <= d <= "2025-06-30" else ("Q3" if "2025-07-01" <= d <= "2025-09-30" else "Other")
    )
    reasons = sorted(cancelled["cancellation_reason"].dropna().unique())
    cancellation_reasons = []
    for reason in reasons:
        sub = cancelled[cancelled["cancellation_reason"] == reason]
        q2_cnt = int((sub["cancel_quarter"] == "Q2").sum())
        q3_cnt = int((sub["cancel_quarter"] == "Q3").sum())
        eu_cnt = int(sub["region"].eq("Europe").sum())
        cancellation_reasons.append(
            {
                "reason": reason,
                "q2_count": q2_cnt,
                "q3_count": q3_cnt,
                "europe_share_pct": round((eu_cnt / len(sub) * 100.0) if len(sub) else 0.0, 2),
                "total": int(len(sub)),
            }
        )
    cancellation_reasons.sort(key=lambda r: r["total"], reverse=True)

    return {
        "dataset": dataset,
        "by_country": by_country,
        "by_plan": by_plan,
        "by_channel": by_channel,
        "cancellation_reasons": cancellation_reasons,
    }
