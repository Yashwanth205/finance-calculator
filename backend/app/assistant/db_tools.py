from __future__ import annotations

from typing import Any

from .. import config
from ..analytics.customers import compute_customer_intelligence
from ..analytics.evidence import get_evidence_center_payload
from ..analytics.executive import compute_executive_overview
from ..analytics.forensics import compute_revenue_forensics
from ..analytics.initiatives import compute_initiatives_lab
from ..analytics.simulator import run_scenario_simulation
from ..database import get_active_dataset, sqlite_cursor
from ..models import ScenarioInput


def get_controlled_live_context(
    current_user: dict,
    active_module: str,
    query: str,
    scenario_params: ScenarioInput | None = None,
) -> dict[str, Any]:
    """
    Controlled, read-only data retrieval layer for the AI Assistant.
    Executes only vetted analytical functions and parameterized SQLite reads.
    Enforces role-based access control (never exposes user credentials/sessions
    or restricted modules).
    """
    db_path = config.DB_PATH
    role = current_user["role"]
    q_lower = query.lower()

    with sqlite_cursor(db_path) as conn:
        active_ds = get_active_dataset(conn)

    # Always provide lightweight executive & dataset summary for grounding
    overview = compute_executive_overview(db_path)
    context: dict[str, Any] = {
        "active_dataset": {
            "name": active_ds["name"] if active_ds else None,
            "is_synthetic": active_ds["is_synthetic"] if active_ds else True,
            "row_counts": active_ds["row_counts"] if active_ds else {},
        },
        "executive_kpis": overview["kpis"],
        "quarterly_comparison": overview["quarterly_comparison"],
        "sources_used": ["Executive KPIs (invoices, workspaces, referral_payouts)"],
    }

    wants_forensics = (
        active_module == "forensics"
        or any(k in q_lower for k in ("decline", "drop", "fell", "bridge", "waterfall", "refund", "fail", "cancel", "unexplained", "why", "europe", "price"))
    )
    wants_customers = (
        active_module == "customers"
        or any(k in q_lower for k in ("country", "countries", "plan", "starter", "pro", "business", "channel", "segment", "uk", "de", "fr", "us", "ca"))
    )
    wants_initiatives = (
        active_module == "initiatives"
        or any(k in q_lower for k in ("initiative", "onboarding", "experiment", "ab test", "a/b", "price", "europe", "referral", "roi", "payout", "keep", "change", "stop", "p-value", "significant", "did"))
    )
    wants_evidence = (
        active_module == "evidence"
        or any(k in q_lower for k in ("decision", "approve", "review", "audit", "lineage", "status", "history", "proposed"))
    )
    wants_simulator = (
        active_module == "simulator"
        or any(k in q_lower for k in ("simulat", "scenario", "what if", "what-if", "modeled", "elasticity", "dunning", "bounty"))
    )

    if wants_forensics:
        forensics = compute_revenue_forensics(db_path)
        context["revenue_forensics"] = {
            "summary": forensics["summary"],
            "price_mix_subcomponents": forensics["price_mix_subcomponents"],
            "cancellation_detail": forensics["cancellation_detail"],
            "waterfall": forensics["waterfall"],
            "regional_sep_comparison": forensics["regional_sep_comparison"],
        }
        context["sources_used"].append("Revenue Forensics Bridge (invoices, workspaces)")

    if wants_customers:
        customers = compute_customer_intelligence(db_path)
        context["customer_intelligence"] = {
            "by_country": customers["by_country"],
            "by_plan": customers["by_plan"],
            "by_channel": customers["by_channel"],
            "cancellation_reasons": customers["cancellation_reasons"],
        }
        context["sources_used"].append("Customer Intelligence Segments (workspaces, invoices)")

    if wants_initiatives:
        lab = compute_initiatives_lab(db_path)
        context["initiatives_lab"] = lab["initiatives"]
        context["sources_used"].append("Initiative Impact Lab (RCT z-test, DiD HC1, Welch t-test)")

    if wants_evidence:
        ev = get_evidence_center_payload(db_path)
        context["evidence_and_decisions"] = {
            "decisions": [
                {
                    "decision_id": d["decision_id"],
                    "initiative_name": d["initiative_name"],
                    "recommended_action": d["recommended_action"],
                    "decision_status": d["decision_status"],
                    "owner": d["owner"],
                    "rationale": d["rationale"],
                    "updated_by": d.get("updated_by"),
                    "updated_at": d["updated_at"],
                }
                for d in ev["decisions"]
            ],
            "recent_audit_logs": [
                {
                    "event_type": a["event_type"],
                    "actor": a["actor"],
                    "summary": a["summary"],
                    "created_at": a["created_at"],
                }
                for a in ev["audit_logs"][:12]
            ],
        }
        context["sources_used"].append("Evidence & Decision Register + Audit Trail (SQLite)")

    # RBAC-checked Scenario Simulator context
    if wants_simulator:
        if role in ("analyst", "admin"):
            params = scenario_params or ScenarioInput(
                eu_price_change_pct=5.0,
                eu_price_elasticity=-1.35,
                referral_bounty_usd=45.0,
                referral_min_paid_days=60,
                onboarding_rollout_pct=100.0,
                payment_retry_recovery_pct=45.0,
            )
            sim = run_scenario_simulation(params, db_path)
            context["scenario_simulator"] = {
                "result_classification": sim["result_classification"],
                "inputs": sim["inputs"],
                "observed_baseline": sim["observed_baseline"],
                "modeled_outcome": sim["modeled_outcome"],
                "driver_breakdown": sim["driver_breakdown"],
            }
            context["sources_used"].append("Scenario Simulator (MODELED ESTIMATE vs OBSERVED BASELINE)")
        else:
            context["scenario_simulator_access"] = (
                "Access restricted: Scenario Simulator modeling is restricted to Analyst and Admin roles."
            )

    # Admin-only dataset & user count metadata (never exposes passwords/tokens; non-admins get 0 user list info)
    if active_module == "admin" or "user" in q_lower or "role" in q_lower or "dataset" in q_lower:
        if role == "admin":
            with sqlite_cursor(db_path) as conn:
                user_counts = conn.execute(
                    "SELECT role, COUNT(*) AS cnt, SUM(is_active) AS active_cnt FROM users GROUP BY role"
                ).fetchall()
                ds_rows = conn.execute(
                    "SELECT dataset_id, name, source_type, is_synthetic, is_active, created_at FROM datasets ORDER BY created_at DESC"
                ).fetchall()
            context["admin_summary"] = {
                "user_role_counts": [dict(r) for r in user_counts],
                "stored_datasets": [dict(r) for r in ds_rows],
            }
            context["sources_used"].append("Admin Registry (users summary, datasets)")
        elif "user" in q_lower and ("list" in q_lower or "email" in q_lower or "password" in q_lower or "manage" in q_lower):
            context["admin_access_note"] = (
                "Access restricted: User directory and role management details are only available to Admin users."
            )

    return context
