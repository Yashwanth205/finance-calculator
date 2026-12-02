from pathlib import Path

from backend.app.analytics.customers import compute_customer_intelligence
from backend.app.analytics.executive import compute_executive_overview
from backend.app.analytics.forensics import compute_revenue_forensics
from backend.app.analytics.initiatives import compute_initiatives_lab
from backend.app.analytics.simulator import run_scenario_simulation
from backend.app.data_generator import ensure_synthetic_demo_seeded
from backend.app.database import init_db, sqlite_cursor
from backend.app.models import ScenarioInput


def _setup_temp_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "test_ri.db"
    init_db(db_path)
    with sqlite_cursor(db_path) as conn:
        ensure_synthetic_demo_seeded(conn)
    return db_path


def test_executive_overview_synthetic_calibration(tmp_path: Path):
    db_path = _setup_temp_db(tmp_path)
    ov = compute_executive_overview(db_path)
    assert ov["dataset"]["is_synthetic"] is True
    assert ov["kpis"]["net_revenue"]["delta_pct"] < 0
    assert ov["kpis"]["signups"]["delta_pct"] == 22.0
    assert ov["kpis"]["retention_30d_pct"]["q3"] > ov["kpis"]["retention_30d_pct"]["q2"]
    assert len(ov["monthly_series"]) >= 6


def test_forensics_waterfall_reconciles_with_unexplained_remainder(tmp_path: Path):
    db_path = _setup_temp_db(tmp_path)
    forensics = compute_revenue_forensics(db_path)
    summary = forensics["summary"]
    assert summary["reconciled"] is True

    steps = forensics["waterfall"]
    q2 = steps[0]["amount"]
    q3 = steps[-1]["amount"]
    drivers_sum = sum(s["amount"] for s in steps[1:-1])
    assert abs((q2 + drivers_sum) - q3) < 0.05
    assert any(s["step"] == "Unexplained Remainder" for s in steps)


def test_customer_intelligence_dimensions(tmp_path: Path):
    db_path = _setup_temp_db(tmp_path)
    cust = compute_customer_intelligence(db_path)
    assert len(cust["by_country"]) == 8
    assert {r["plan_tier"] for r in cust["by_plan"]} == {"Starter", "Pro", "Business"}
    assert any(c["channel"] == "partner_referral" for c in cust["by_channel"])
    assert len(cust["cancellation_reasons"]) >= 3


def test_initiatives_statistical_tests_and_recommendations(tmp_path: Path):
    db_path = _setup_temp_db(tmp_path)
    lab = compute_initiatives_lab(db_path)
    by_key = {i["initiative_key"]: i for i in lab["initiatives"]}

    assert by_key["onboarding_flow"]["recommendation"] in ("KEEP", "CHANGE", "STOP")
    assert by_key["onboarding_flow"]["experiment_metrics"]["retention_30d"]["p_value"] < 0.05

    assert by_key["eu_price_increase"]["did_metrics"]["monthly_cancellation_rate"]["p_value"] < 0.05
    assert by_key["partner_referral"]["comparison_metrics"]["paid_conversion"]["p_value"] < 0.05


def test_simulator_tags_modeled_vs_observed(tmp_path: Path):
    db_path = _setup_temp_db(tmp_path)
    sim = run_scenario_simulation(
        ScenarioInput(
            eu_price_change_pct=5.0,
            eu_price_elasticity=-1.35,
            referral_bounty_usd=45.0,
            referral_min_paid_days=60,
            onboarding_rollout_pct=100.0,
            payment_retry_recovery_pct=45.0,
        ),
        db_path=db_path,
    )
    assert sim["result_classification"] == "MODELED_ESTIMATE"
    assert sim["observed_baseline"]["result_type"] == "observed_baseline"
    assert sim["modeled_outcome"]["result_type"] == "modeled_estimate"
    assert sim["modeled_outcome"]["q3_net_contribution"] > sim["observed_baseline"]["q3_net_contribution"]
