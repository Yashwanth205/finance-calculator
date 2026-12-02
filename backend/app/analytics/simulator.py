from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import DB_PATH
from ..models import ScenarioInput
from .common import load_active_frames
from .initiatives import EUROPE_COUNTRIES


def run_scenario_simulation(params: ScenarioInput, db_path: Path = DB_PATH) -> dict[str, Any]:
    """
    Simulate counterfactual Q3 outcomes from observed Q2/Q3 baselines.
    Every projected output is explicitly tagged as `modeled_estimate` and compared
    side-by-side with `observed_baseline`.
    """
    dataset, ws, inv, pay = load_active_frames(db_path)

    inv_q2 = inv[inv["quarter"] == "Q2"]
    inv_q3 = inv[inv["quarter"] == "Q3"]
    ws_q3 = ws[ws["quarter"] == "Q3"]

    obs_q2_rev = float(inv_q2["net_revenue"].sum())
    obs_q3_rev = float(inv_q3["net_revenue"].sum())
    obs_q3_payouts = float(pay[pay["payout_date"] >= "2025-07-01"]["payout_amount"].sum()) if not pay.empty else 0.0
    obs_q3_contrib = obs_q3_rev - obs_q3_payouts
    obs_q3_ret_pct = float(ws_q3["retained_30d"].mean() * 100.0) if len(ws_q3) else 0.0

    # 1. European September pricing counterfactual
    eu_sep = inv_q3[(inv_q3["country"].isin(EUROPE_COUNTRIES)) & (inv_q3["billing_month"] == "2025-09")]
    # Underlying pre-hike EU September gross & net
    eu_sep_base_net = float(
        (eu_sep["net_revenue"] / eu_sep["price_change_applied"].map({1: 1.15, 0: 1.0})).sum()
    )
    obs_eu_sep_net = float(eu_sep["net_revenue"].sum())

    # Estimate EU Sep revenue loss from the actual +15% hike cancellations/refunds/failures
    # Under counterfactual eu_price_change_pct:
    p_ratio = params.eu_price_change_pct / 100.0
    # Elasticity applies symmetrically to price increases; mild positive volume response on price cuts capped
    vol_response = max(-0.45, min(0.15, params.eu_price_elasticity * max(0.0, p_ratio) + (-0.25 * min(0.0, p_ratio))))
    # Reconstruct pre-shock EU Sep capacity (approx 1 / (1 - 0.145) of surviving Sep volume if 15% hike caused ~14.5% extra Sep loss)
    pre_shock_eu_sep_capacity = eu_sep_base_net * 1.14
    modeled_eu_sep_net = pre_shock_eu_sep_capacity * (1.0 + p_ratio) * (1.0 + vol_response)
    eu_rev_delta = modeled_eu_sep_net - obs_eu_sep_net

    # 2. Payment failure dunning recovery counterfactual
    obs_q3_failed = float(inv_q3["payment_failed_amount"].sum())
    recovered_failed_rev = obs_q3_failed * (params.payment_retry_recovery_pct / 100.0)

    # 3. Onboarding rollout % counterfactual relative to Q3 observed rollout (~83% of Q3 signups got new_flow)
    obs_new_share = float((ws_q3["onboarding_variant"] == "new_flow").mean()) if len(ws_q3) else 0.0
    target_share = params.onboarding_rollout_pct / 100.0
    # Observed RCT lift: +15 pp retention, ~0 to +1 pp paid conversion per 100% shift
    delta_share = target_share - obs_new_share
    modeled_ret_pct = max(0.0, min(100.0, obs_q3_ret_pct + delta_share * 15.0))
    # Modest revenue effect from onboarding retention shift on Q3 cohort
    onboarding_rev_delta = len(ws_q3) * delta_share * 0.015 * 45.0

    # 4. Partner referral payout structure counterfactual
    aug_sep_ref = ws[(ws["signup_date"] >= "2025-08-01") & (ws["acquisition_channel"] == "partner_referral")]
    n_ref = len(aug_sep_ref)
    paid_ref = int((aug_sep_ref["converted_paid"] == 1).sum())
    retained_paid_ref = int(((aug_sep_ref["converted_paid"] == 1) & (aug_sep_ref["is_cancelled"] == 0)).sum())

    if params.referral_min_paid_days == 0:
        # Pay on every signup
        # If bounty drops below $45, partner volume scales sublinearly (elasticity ~ 0.6)
        vol_factor = (params.referral_bounty_usd / 45.0) ** 0.55 if params.referral_bounty_usd > 0 else 0.0
        modeled_payouts = n_ref * vol_factor * params.referral_bounty_usd
        # Lost revenue if referral volume shrinks
        ref_rev_base = float(
            inv_q3[inv_q3["workspace_id"].isin(aug_sep_ref["workspace_id"])]["net_revenue"].sum()
        )
        ref_rev_delta = ref_rev_base * (vol_factor - 1.0)
    else:
        # Qualified payout only on workspaces that convert to paid and stay active past tenure gate
        tenure_factor = max(0.35, 1.0 - (params.referral_min_paid_days / 120.0))
        qualified_count = paid_ref * tenure_factor if params.referral_min_paid_days <= 30 else retained_paid_ref * tenure_factor
        modeled_payouts = qualified_count * params.referral_bounty_usd
        # Higher quality filter trims low-intent free signups without losing paid revenue
        ref_rev_delta = 0.0

    modeled_q3_rev = obs_q3_rev + eu_rev_delta + recovered_failed_rev + onboarding_rev_delta + ref_rev_delta
    modeled_q3_contrib = modeled_q3_rev - modeled_payouts

    modeled_vs_q2_pct = ((modeled_q3_rev - obs_q2_rev) / obs_q2_rev * 100.0) if obs_q2_rev else 0.0
    modeled_vs_q3_abs = modeled_q3_rev - obs_q3_rev
    modeled_vs_q3_pct = (modeled_vs_q3_abs / obs_q3_rev * 100.0) if obs_q3_rev else 0.0

    return {
        "dataset": dataset,
        "result_classification": "MODELED_ESTIMATE",
        "disclaimer": (
            "Modeled outputs are counterfactual scenario estimates derived from parameterized elasticity and "
            "qualification rules. They are NOT observed historical outcomes."
        ),
        "inputs": params.model_dump(),
        "observed_baseline": {
            "result_type": "observed_baseline",
            "q2_net_revenue": round(obs_q2_rev, 2),
            "q3_net_revenue": round(obs_q3_rev, 2),
            "q3_referral_payouts": round(obs_q3_payouts, 2),
            "q3_net_contribution": round(obs_q3_contrib, 2),
            "q3_retention_30d_pct": round(obs_q3_ret_pct, 2),
            "q3_vs_q2_revenue_pct": round(((obs_q3_rev - obs_q2_rev) / obs_q2_rev * 100.0) if obs_q2_rev else 0.0, 2),
        },
        "modeled_outcome": {
            "result_type": "modeled_estimate",
            "q3_net_revenue": round(modeled_q3_rev, 2),
            "q3_referral_payouts": round(modeled_payouts, 2),
            "q3_net_contribution": round(modeled_q3_contrib, 2),
            "q3_retention_30d_pct": round(modeled_ret_pct, 2),
            "delta_vs_observed_q3_usd": round(modeled_vs_q3_abs, 2),
            "delta_vs_observed_q3_pct": round(modeled_vs_q3_pct, 2),
            "delta_vs_observed_q2_pct": round(modeled_vs_q2_pct, 2),
            "net_contribution_gain_usd": round(modeled_q3_contrib - obs_q3_contrib, 2),
        },
        "driver_breakdown": [
            {
                "driver": "EU Pricing Adjustment Counterfactual",
                "impact_usd": round(eu_rev_delta, 2),
                "type": "modeled_estimate",
            },
            {
                "driver": "Smart Dunning / Payment Recovery",
                "impact_usd": round(recovered_failed_rev, 2),
                "type": "modeled_estimate",
            },
            {
                "driver": "Onboarding Rollout Mix",
                "impact_usd": round(onboarding_rev_delta, 2),
                "type": "modeled_estimate",
            },
            {
                "driver": "Referral Volume & Payout Savings",
                "impact_usd": round((obs_q3_payouts - modeled_payouts) + ref_rev_delta, 2),
                "type": "modeled_estimate",
            },
        ],
    }
