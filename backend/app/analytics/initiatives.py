from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from ..config import DB_PATH
from .common import load_active_frames, two_proportion_z_test, welch_t_test, wilson_ci


EUROPE_COUNTRIES = {"UK", "DE", "FR", "NL", "ES"}


def _did_proportion_test(
    df_panel: pd.DataFrame,
    outcome_col: str,
    treat_col: str = "is_eu",
    post_col: str = "is_sep",
) -> dict[str, float]:
    """
    Compute 2x2 Difference-in-Differences on binary workspace-month panel with
    heteroskedasticity-robust (HC1) standard errors.
    """
    if df_panel.empty:
        return {"did": 0.0, "se": 0.0, "z_stat": 0.0, "p_value": 1.0, "ci_low": 0.0, "ci_high": 0.0}

    y = df_panel[outcome_col].to_numpy(dtype=float)
    t = df_panel[treat_col].to_numpy(dtype=float)
    p = df_panel[post_col].to_numpy(dtype=float)
    tp = t * p

    X = np.column_stack([np.ones(len(y)), t, p, tp])
    # OLS fit
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    # HC1 sandwich covariance
    scale = n / max(1, (n - k))
    meat = X.T @ ((resid ** 2)[:, None] * X)
    cov = scale * XtX_inv @ meat @ XtX_inv
    se = float(math.sqrt(max(1e-16, cov[3, 3])))
    did = float(beta[3])
    z_stat = did / se
    p_value = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))
    return {
        "did": did,
        "se": se,
        "z_stat": float(z_stat),
        "p_value": p_value,
        "ci_low": float(did - 1.96 * se),
        "ci_high": float(did + 1.96 * se),
    }


def evaluate_onboarding_initiative(ws: pd.DataFrame) -> dict[str, Any]:
    exp = ws[ws["in_onboarding_experiment"] == 1].copy()
    ctrl = exp[exp["experiment_cohort"] == "control"]
    trt = exp[exp["experiment_cohort"] == "treatment"]

    n_ctrl, n_trt = len(ctrl), len(trt)
    ret_ctrl_s = int(ctrl["retained_30d"].sum())
    ret_trt_s = int(trt["retained_30d"].sum())
    conv_ctrl_s = int(ctrl["converted_paid"].sum())
    conv_trt_s = int(trt["converted_paid"].sum())

    ret_test = two_proportion_z_test(ret_ctrl_s, n_ctrl, ret_trt_s, n_trt)
    conv_test = two_proportion_z_test(conv_ctrl_s, n_ctrl, conv_trt_s, n_trt)

    ctrl_ret_ci = wilson_ci(ret_ctrl_s, n_ctrl)
    trt_ret_ci = wilson_ci(ret_trt_s, n_trt)
    ctrl_conv_ci = wilson_ci(conv_ctrl_s, n_ctrl)
    trt_conv_ci = wilson_ci(conv_trt_s, n_trt)

    # Randomization balance check across test countries
    balance_p = 1.0
    if n_ctrl > 0 and n_trt > 0 and exp["country"].nunique() >= 2:
        ct = pd.crosstab(exp["experiment_cohort"], exp["country"])
        if ct.shape[0] >= 2 and ct.shape[1] >= 2:
            _, balance_p, _, _ = stats.chi2_contingency(ct)

    # Observational post-rollout Q3 vs Q2 check
    q2_leg = ws[(ws["quarter"] == "Q2") & (ws["onboarding_variant"] == "legacy")]
    q3_new = ws[(ws["quarter"] == "Q3") & (ws["onboarding_variant"] == "new_flow")]
    obs_ret_test = two_proportion_z_test(
        int(q2_leg["retained_30d"].sum()),
        len(q2_leg),
        int(q3_new["retained_30d"].sum()),
        len(q3_new),
    )

    ret_sig = ret_test["p_value"] < 0.05 and ret_test["diff"] > 0
    conv_sig = conv_test["p_value"] < 0.05

    if ret_sig and (conv_test["diff"] >= -0.02 or not conv_sig):
        recommendation = "KEEP"
        headline = (
            "Keep the new onboarding flow; add paywall/activation nudges to convert retained free workspaces."
            if not conv_sig or conv_test["diff"] <= 0
            else "Keep the new onboarding flow; it improved both 30-day retention and paid conversion."
        )
    elif ret_test["diff"] < 0 and ret_sig:
        recommendation = "STOP"
        headline = "Stop the new onboarding flow; randomized test shows significant retention decline."
    else:
        recommendation = "CHANGE"
        headline = "Iterate on the onboarding flow; randomized evidence is inconclusive or mixed."

    return {
        "initiative_key": "onboarding_flow",
        "name": "New Onboarding Flow",
        "launch_context": "Randomized A/B test in UK & CA (Jun 10–Jul 14), global rollout Jul 15",
        "recommendation": recommendation,
        "headline": headline,
        "statistical_method": "Two-proportion z-test with 95% Wilson confidence intervals (RCT) + Chi-square country balance check",
        "experiment_metrics": {
            "sample_size_control": n_ctrl,
            "sample_size_treatment": n_trt,
            "test_countries": sorted(exp["country"].unique().tolist()),
            "balance_check_p_value": round(float(balance_p), 4),
            "retention_30d": {
                "control_pct": round(ret_test["p1"] * 100.0, 2),
                "control_ci_pct": [round(ctrl_ret_ci[0] * 100.0, 2), round(ctrl_ret_ci[1] * 100.0, 2)],
                "treatment_pct": round(ret_test["p2"] * 100.0, 2),
                "treatment_ci_pct": [round(trt_ret_ci[0] * 100.0, 2), round(trt_ret_ci[1] * 100.0, 2)],
                "lift_pp": round(ret_test["diff"] * 100.0, 2),
                "lift_ci_pp": [round(ret_test["ci_low"] * 100.0, 2), round(ret_test["ci_high"] * 100.0, 2)],
                "z_stat": round(ret_test["z_stat"], 3),
                "p_value": round(ret_test["p_value"], 6),
                "statistically_significant": bool(ret_test["p_value"] < 0.05),
            },
            "paid_conversion": {
                "control_pct": round(conv_test["p1"] * 100.0, 2),
                "control_ci_pct": [round(ctrl_conv_ci[0] * 100.0, 2), round(ctrl_conv_ci[1] * 100.0, 2)],
                "treatment_pct": round(conv_test["p2"] * 100.0, 2),
                "treatment_ci_pct": [round(trt_conv_ci[0] * 100.0, 2), round(trt_conv_ci[1] * 100.0, 2)],
                "lift_pp": round(conv_test["diff"] * 100.0, 2),
                "lift_ci_pp": [round(conv_test["ci_low"] * 100.0, 2), round(conv_test["ci_high"] * 100.0, 2)],
                "z_stat": round(conv_test["z_stat"], 3),
                "p_value": round(conv_test["p_value"], 6),
                "statistically_significant": bool(conv_test["p_value"] < 0.05),
            },
        },
        "observational_post_launch": {
            "q2_legacy_retention_pct": round(obs_ret_test["p1"] * 100.0, 2),
            "q3_new_flow_retention_pct": round(obs_ret_test["p2"] * 100.0, 2),
            "q3_sample_size": len(q3_new),
            "caveat": "Post-rollout Q3 comparison includes seasonal shifts and August partner referral mix.",
        },
        "assumptions": [
            "SUTVA / minimal cross-country contamination between UK/CA test cohorts.",
            "30-day retention is measured consistently across legacy and new onboarding cohorts.",
        ],
        "uncertainty": (
            f"RCT sample size ({n_ctrl} control, {n_trt} treatment) gives 95% CI of "
            f"[{ret_test['ci_low']*100:.1f}, {ret_test['ci_high']*100:.1f}] pp for retention lift, "
            f"while paid conversion CI spans [{conv_test['ci_low']*100:.1f}, {conv_test['ci_high']*100:.1f}] pp."
        ),
    }


def evaluate_eu_price_initiative(ws: pd.DataFrame, inv: pd.DataFrame) -> dict[str, Any]:
    # Build invoice-level panel for Q3 (Jul-Aug Pre vs Sep Post) comparing Europe vs Non-Europe
    inv_q3 = inv[inv["quarter"] == "Q3"].copy()
    inv_q3["is_eu"] = inv_q3["country"].isin(EUROPE_COUNTRIES).astype(int)
    inv_q3["is_sep"] = (inv_q3["billing_month"] == "2025-09").astype(int)
    inv_q3["is_failed"] = (inv_q3["status"] == "failed").astype(int)
    inv_q3["is_refunded"] = (inv_q3["status"] == "refunded").astype(int)

    fail_did = _did_proportion_test(inv_q3, "is_failed")
    refund_did = _did_proportion_test(inv_q3, "is_refunded")

    # Build workspace-month panel for cancellations among paid workspaces active entering each Q3 month
    paid_ws = ws[ws["converted_paid"] == 1].copy()
    panel_rows = []
    for ym in ("2025-07", "2025-08", "2025-09"):
        month_start = f"{ym}-01"
        month_end = f"{ym}-31"
        eligible = paid_ws[
            (paid_ws["signup_date"] <= month_end)
            & (
                paid_ws["cancellation_date"].isna()
                | (paid_ws["cancellation_date"] >= month_start)
            )
        ]
        for row in eligible.itertuples(index=False):
            c_dt = row.cancellation_date if isinstance(row.cancellation_date, str) else ""
            cancelled_in_month = 1 if (c_dt.startswith(ym)) else 0
            panel_rows.append(
                {
                    "is_eu": 1 if row.country in EUROPE_COUNTRIES else 0,
                    "is_sep": 1 if ym == "2025-09" else 0,
                    "cancelled": cancelled_in_month,
                }
            )
    cancel_panel = pd.DataFrame(panel_rows)
    cancel_did = _did_proportion_test(cancel_panel, "cancelled")

    # Summary rates Pre (Jul-Aug) vs Post (Sep)
    def _rate(df, eu_val, sep_val, col):
        sub = df[(df["is_eu"] == eu_val) & (df["is_sep"] == sep_val)]
        return float(sub[col].mean() * 100.0) if len(sub) else 0.0

    eu_pre_cancel = _rate(cancel_panel, 1, 0, "cancelled")
    eu_post_cancel = _rate(cancel_panel, 1, 1, "cancelled")
    non_eu_pre_cancel = _rate(cancel_panel, 0, 0, "cancelled")
    non_eu_post_cancel = _rate(cancel_panel, 0, 1, "cancelled")

    eu_pre_fail = _rate(inv_q3, 1, 0, "is_failed")
    eu_post_fail = _rate(inv_q3, 1, 1, "is_failed")
    eu_pre_refund = _rate(inv_q3, 1, 0, "is_refunded")
    eu_post_refund = _rate(inv_q3, 1, 1, "is_refunded")

    # Revenue impact: EU Aug vs Sep vs Non-EU Aug vs Sep
    eu_aug_rev = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["billing_month"] == "2025-08")]["net_revenue"].sum())
    eu_sep_rev = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["billing_month"] == "2025-09")]["net_revenue"].sum())
    non_eu_aug_rev = float(inv_q3[(inv_q3["is_eu"] == 0) & (inv_q3["billing_month"] == "2025-08")]["net_revenue"].sum())
    non_eu_sep_rev = float(inv_q3[(inv_q3["is_eu"] == 0) & (inv_q3["billing_month"] == "2025-09")]["net_revenue"].sum())

    eu_mom_pct = ((eu_sep_rev - eu_aug_rev) / eu_aug_rev * 100.0) if eu_aug_rev else 0.0
    non_eu_mom_pct = ((non_eu_sep_rev - non_eu_aug_rev) / non_eu_aug_rev * 100.0) if non_eu_aug_rev else 0.0

    eu_price_lift = float(
        (inv_q3.loc[inv_q3["price_change_applied"] == 1, "list_price"] * (0.15 / 1.15)).sum()
    )
    eu_sep_refunds = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["is_sep"] == 1)]["refund_amount"].sum())
    eu_aug_refunds = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["billing_month"] == "2025-08")]["refund_amount"].sum())
    eu_sep_failed = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["is_sep"] == 1)]["payment_failed_amount"].sum())
    eu_aug_failed = float(inv_q3[(inv_q3["is_eu"] == 1) & (inv_q3["billing_month"] == "2025-08")]["payment_failed_amount"].sum())

    # Dynamic recommendation
    severe_churn = cancel_did["p_value"] < 0.05 and cancel_did["did"] > 0.04
    net_rev_dropped = eu_mom_pct < non_eu_mom_pct - 2.0
    if severe_churn and net_rev_dropped:
        if eu_mom_pct < -8.0:
            recommendation = "STOP"
            headline = "Stop the blanket 15% EU price hike; cancellations, refunds, and declines erased the price gain."
        else:
            recommendation = "CHANGE"
            headline = "Change the EU price increase: roll back for Starter/existing cohorts and re-test a smaller +5–8% hike on new Pro/Business signups."
    elif not severe_churn and eu_mom_pct > non_eu_mom_pct:
        recommendation = "KEEP"
        headline = "Keep the European price increase; net revenue expanded without excessive churn."
    else:
        recommendation = "CHANGE"
        headline = "Modify the European pricing rollout with grandfathering and pre-billing SCA authorization checks."

    return {
        "initiative_key": "eu_price_increase",
        "name": "European +15% Price Increase",
        "launch_context": "Launched Sep 1 across UK, DE, FR, NL, ES (+15% across Starter, Pro, Business)",
        "recommendation": recommendation,
        "headline": headline,
        "statistical_method": "Difference-in-Differences (Europe vs Non-Europe, Jul–Aug Pre vs Sep Post) with HC1 robust standard errors",
        "did_metrics": {
            "monthly_cancellation_rate": {
                "eu_pre_pct": round(eu_pre_cancel, 2),
                "eu_post_pct": round(eu_post_cancel, 2),
                "non_eu_pre_pct": round(non_eu_pre_cancel, 2),
                "non_eu_post_pct": round(non_eu_post_cancel, 2),
                "did_pp": round(cancel_did["did"] * 100.0, 2),
                "did_ci_pp": [round(cancel_did["ci_low"] * 100.0, 2), round(cancel_did["ci_high"] * 100.0, 2)],
                "p_value": round(cancel_did["p_value"], 6),
                "statistically_significant": bool(cancel_did["p_value"] < 0.05),
            },
            "payment_failure_rate": {
                "eu_pre_pct": round(eu_pre_fail, 2),
                "eu_post_pct": round(eu_post_fail, 2),
                "did_pp": round(fail_did["did"] * 100.0, 2),
                "p_value": round(fail_did["p_value"], 6),
                "statistically_significant": bool(fail_did["p_value"] < 0.05),
            },
            "refund_rate": {
                "eu_pre_pct": round(eu_pre_refund, 2),
                "eu_post_pct": round(eu_post_refund, 2),
                "did_pp": round(refund_did["did"] * 100.0, 2),
                "p_value": round(refund_did["p_value"], 6),
                "statistically_significant": bool(refund_did["p_value"] < 0.05),
            },
            "revenue_comparison": {
                "eu_aug_net_revenue": round(eu_aug_rev, 2),
                "eu_sep_net_revenue": round(eu_sep_rev, 2),
                "eu_mom_pct": round(eu_mom_pct, 2),
                "non_eu_aug_net_revenue": round(non_eu_aug_rev, 2),
                "non_eu_sep_net_revenue": round(non_eu_sep_rev, 2),
                "non_eu_mom_pct": round(non_eu_mom_pct, 2),
                "eu_gross_price_lift_collected": round(eu_price_lift, 2),
                "eu_incremental_refunds": round(eu_sep_refunds - eu_aug_refunds, 2),
                "eu_incremental_failures": round(eu_sep_failed - eu_aug_failed, 2),
            },
        },
        "assumptions": [
            "Parallel pre-trends between European and non-European cohorts during July–August 2025.",
            "No simultaneous EU-only product outage or regulatory billing mandate on September 1.",
        ],
        "uncertainty": (
            f"Only 1 post-treatment month (September) is observed; long-run churn decay and potential "
            f"dunning recovery in October remain unobserved (DiD cancellation 95% CI: "
            f"[{cancel_did['ci_low']*100:.1f}, {cancel_did['ci_high']*100:.1f}] pp)."
        ),
    }


def evaluate_referral_initiative(ws: pd.DataFrame, inv: pd.DataFrame, pay: pd.DataFrame) -> dict[str, Any]:
    aug_sep = ws[ws["signup_date"] >= "2025-08-01"].copy()
    ref = aug_sep[aug_sep["acquisition_channel"] == "partner_referral"]
    non_ref = aug_sep[aug_sep["acquisition_channel"] != "partner_referral"]

    n_ref, n_non = len(ref), len(non_ref)
    conv_ref_s = int(ref["converted_paid"].sum())
    conv_non_s = int(non_ref["converted_paid"].sum())
    ret_ref_s = int(ref["retained_30d"].sum())
    ret_non_s = int(non_ref["retained_30d"].sum())

    conv_test = two_proportion_z_test(conv_non_s, n_non, conv_ref_s, n_ref)
    ret_test = two_proportion_z_test(ret_non_s, n_non, ret_ref_s, n_ref)

    # Revenue per signed-up workspace (Welch t-test)
    ws_rev = inv.groupby("workspace_id")["net_revenue"].sum().reset_index()
    ref_rev_arr = ref.merge(ws_rev, on="workspace_id", how="left")["net_revenue"].fillna(0.0).to_numpy()
    non_rev_arr = non_ref.merge(ws_rev, on="workspace_id", how="left")["net_revenue"].fillna(0.0).to_numpy()
    rev_ttest = welch_t_test(non_rev_arr, ref_rev_arr)

    total_payouts = float(pay["payout_amount"].sum()) if not pay.empty else 0.0
    referred_net_revenue = float(ref_rev_arr.sum())
    net_contribution = referred_net_revenue - total_payouts
    roi_ratio = (referred_net_revenue / total_payouts) if total_payouts > 0 else 0.0
    cac_per_paid = (total_payouts / conv_ref_s) if conv_ref_s > 0 else 0.0

    # Dynamic recommendation
    if total_payouts > 0 and net_contribution < 0 and conv_test["p_value"] < 0.05 and conv_test["diff"] < 0:
        if roi_ratio < 0.45:
            recommendation = "STOP"
            headline = "Stop paying per-workspace signup bounties; negative ROI and severe adverse selection in conversion."
        else:
            recommendation = "CHANGE"
            headline = "Change referral incentives from per-signup bounties to qualified paid-retention payouts after 60 days."
    elif net_contribution > 0 and roi_ratio >= 1.5:
        recommendation = "KEEP"
        headline = "Keep the partner referral programme; unit economics are positive."
    else:
        recommendation = "CHANGE"
        headline = "Restructure partner payout qualification to eliminate unmonetized workspace bounties."

    return {
        "initiative_key": "partner_referral",
        "name": "Partner Referral Programme",
        "launch_context": "Launched Aug 1 paying partners per new workspace created",
        "recommendation": recommendation,
        "headline": headline,
        "statistical_method": "Two-proportion z-test (conversion & retention) + Welch's t-test (revenue/workspace)",
        "comparison_metrics": {
            "referred_signups": n_ref,
            "non_referred_signups": n_non,
            "referred_paid_workspaces": conv_ref_s,
            "paid_conversion": {
                "non_referred_pct": round(conv_test["p1"] * 100.0, 2),
                "referred_pct": round(conv_test["p2"] * 100.0, 2),
                "diff_pp": round(conv_test["diff"] * 100.0, 2),
                "diff_ci_pp": [round(conv_test["ci_low"] * 100.0, 2), round(conv_test["ci_high"] * 100.0, 2)],
                "p_value": round(conv_test["p_value"], 6),
                "statistically_significant": bool(conv_test["p_value"] < 0.05),
            },
            "retention_30d": {
                "non_referred_pct": round(ret_test["p1"] * 100.0, 2),
                "referred_pct": round(ret_test["p2"] * 100.0, 2),
                "diff_pp": round(ret_test["diff"] * 100.0, 2),
                "p_value": round(ret_test["p_value"], 6),
                "statistically_significant": bool(ret_test["p_value"] < 0.05),
            },
            "unit_economics": {
                "total_payouts_usd": round(total_payouts, 2),
                "referred_q3_net_revenue_usd": round(referred_net_revenue, 2),
                "net_contribution_usd": round(net_contribution, 2),
                "roi_multiple": round(roi_ratio, 3),
                "effective_cac_per_paid_usd": round(cac_per_paid, 2),
                "revenue_per_referred_signup_usd": round(rev_ttest["mean_b"], 2),
                "revenue_per_non_referred_signup_usd": round(rev_ttest["mean_a"], 2),
                "welch_t_p_value": round(rev_ttest["p_value"], 6),
            },
        },
        "assumptions": [
            "Only Q3 realized revenue (Aug–Sep) is observed; 6-month LTV could recover a portion of CAC.",
            "Assumes negligible organic cannibalization (workspaces signing up via partner links who would have come organically).",
        ],
        "uncertainty": (
            "August/September referred cohorts have only 1–60 days of billing maturity; delayed upgrades in Q4 "
            "are not yet observed, though current payback exceeds 12 months at observed churn."
        ),
    }


def compute_initiatives_lab(db_path: Path = DB_PATH) -> dict[str, Any]:
    dataset, ws, inv, pay = load_active_frames(db_path)
    initiatives = [
        evaluate_onboarding_initiative(ws),
        evaluate_eu_price_initiative(ws, inv),
        evaluate_referral_initiative(ws, inv, pay),
    ]
    return {
        "dataset": dataset,
        "initiatives": initiatives,
    }
