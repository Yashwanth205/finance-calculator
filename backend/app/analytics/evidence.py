from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import DB_PATH
from ..database import get_active_dataset, record_audit_event, sqlite_cursor
from .executive import compute_executive_overview
from .forensics import compute_revenue_forensics
from .initiatives import compute_initiatives_lab


CALCULATION_LINEAGE = [
    {
        "metric": "Net Revenue (Q2 / Q3)",
        "source_tables": ["invoices"],
        "formula": "SUM(net_revenue) = SUM(gross_billed - refund_amount - payment_failed_amount + timing_drift) grouped by quarter",
        "engine": "DuckDB SQL + Pandas",
        "traceability_notes": "Reconciles directly to invoice ledger rows for active dataset_id.",
    },
    {
        "metric": "Revenue Bridge & Unexplained Remainder",
        "source_tables": ["invoices", "workspaces"],
        "formula": "Q3_Net = Q2_Net + Volume_Effect + Price_Mix_Effect + Cancellations_Drag + Refunds_Delta + Payment_Failures_Delta + Unexplained_Remainder",
        "engine": "Pandas Decomposition",
        "traceability_notes": "Unexplained Remainder is explicitly computed as Q3_Net - (Q2_Net + Sum(Attributed Drivers)) to prevent hidden plug values.",
    },
    {
        "metric": "Onboarding Flow Causal Lift",
        "source_tables": ["workspaces (in_onboarding_experiment = 1)"],
        "formula": "Two-proportion z-test (treatment vs control) with 95% Wilson CIs & Chi-square country balance test",
        "engine": "SciPy Stats",
        "traceability_notes": "Causal inference restricted to UK & CA randomized cohort (Jun 10–Jul 14); global rollout reported separately as observational.",
    },
    {
        "metric": "European Price Increase Impact",
        "source_tables": ["invoices", "workspaces"],
        "formula": "2x2 Difference-in-Differences (Europe vs Non-Europe x Sep vs Jul–Aug) with HC1 robust standard errors",
        "engine": "NumPy OLS + HC1 + SciPy",
        "traceability_notes": "Separates price realization on surviving invoices from Sept cancellation, refund, and card-failure spikes.",
    },
    {
        "metric": "Partner Referral Unit Economics",
        "source_tables": ["workspaces", "invoices", "referral_payouts"],
        "formula": "Net Contribution = SUM(referred net_revenue) - SUM(payout_amount); Welch t-test on revenue/signup; z-test on paid conversion",
        "engine": "DuckDB + SciPy Stats",
        "traceability_notes": "Measures both gross sign-up lift and downstream monetization/bounty cost.",
    },
]


def ensure_initial_decisions_for_dataset(conn: sqlite3.Connection, db_path: Path = DB_PATH) -> None:
    dataset = get_active_dataset(conn)
    if dataset is None:
        return
    ds_id = dataset["dataset_id"]
    exists = conn.execute(
        "SELECT 1 FROM decision_records WHERE dataset_id = ? LIMIT 1", (ds_id,)
    ).fetchone()
    if exists is not None:
        return

    lab = compute_initiatives_lab(db_path)
    now = datetime.now(timezone.utc).isoformat()
    for init in lab["initiatives"]:
        dec_id = f"dec_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO decision_records (
                decision_id, dataset_id, initiative_key, initiative_name,
                recommended_action, decision_status, owner, rationale,
                evidence_summary_json, created_at, updated_at, created_by, updated_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dec_id,
                ds_id,
                init["initiative_key"],
                init["name"],
                init["recommendation"],
                "PROPOSED",
                "Revenue Strategy Committee",
                init["headline"],
                json.dumps({"statistical_method": init["statistical_method"], "uncertainty": init["uncertainty"]}),
                now,
                now,
                "analytical_engine",
                "analytical_engine",
            ),
        )
    record_audit_event(
        conn,
        event_type="decisions_initialized",
        summary=f"Generated initial data-driven decision proposals for dataset {ds_id}",
        details={"count": len(lab["initiatives"])},
        dataset_id=ds_id,
        actor="analytical_engine",
    )


def get_evidence_center_payload(db_path: Path = DB_PATH) -> dict[str, Any]:
    with sqlite_cursor(db_path) as conn:
        ensure_initial_decisions_for_dataset(conn, db_path)
        dataset = get_active_dataset(conn)
        ds_id = dataset["dataset_id"] if dataset else ""

        decisions_rows = conn.execute(
            "SELECT * FROM decision_records WHERE dataset_id = ? ORDER BY created_at DESC",
            (ds_id,),
        ).fetchall()
        audit_rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 50"
        ).fetchall()

    decisions = []
    for r in decisions_rows:
        item = dict(r)
        item["evidence_summary"] = json.loads(item.pop("evidence_summary_json"))
        decisions.append(item)

    audits = []
    for r in audit_rows:
        item = dict(r)
        item["details"] = json.loads(item.pop("details_json"))
        audits.append(item)

    return {
        "dataset": dataset,
        "calculation_lineage": CALCULATION_LINEAGE,
        "decisions": decisions,
        "audit_logs": audits,
    }


def generate_markdown_report(db_path: Path = DB_PATH) -> str:
    overview = compute_executive_overview(db_path)
    forensics = compute_revenue_forensics(db_path)
    lab = compute_initiatives_lab(db_path)
    evidence = get_evidence_center_payload(db_path)

    ds = overview["dataset"]
    k = overview["kpis"]
    f_sum = forensics["summary"]

    lines = [
        "# Revenue Intelligence — Executive Forensics & Decision Report",
        "",
        f"**Active Dataset:** {ds['name']} (`{ds['dataset_id']}`)",
        f"**Data Classification:** {'SYNTHETIC DEMONSTRATION DATA (Not actual company records)' if ds['is_synthetic'] else 'UPLOADED PRODUCTION/EXTERNAL DATA'}",
        f"**Generated At:** {datetime.now(timezone.utc).isoformat()}",
        "",
        "---",
        "",
        "## 1. Executive Summary (Q2 vs Q3 2025)",
        f"- **Net Revenue:** ${k['net_revenue']['q2']:,.2f} (Q2) -> ${k['net_revenue']['q3']:,.2f} (Q3) | **{k['net_revenue']['delta_pct']:+.2f}%** (${k['net_revenue']['delta_abs']:+,.2f})",
        f"- **Workspace Sign-ups:** {k['signups']['q2']:,} (Q2) -> {k['signups']['q3']:,} (Q3) | **{k['signups']['delta_pct']:+.2f}%** ({k['signups']['delta_abs']:+,})",
        f"- **30-Day Workspace Retention:** {k['retention_30d_pct']['q2']:.2f}% (Q2) -> {k['retention_30d_pct']['q3']:.2f}% (Q3) | **{k['retention_30d_pct']['delta_pp']:+.2f} pp**",
        f"- **Paid Conversion Rate:** {k['paid_conversion_pct']['q2']:.2f}% (Q2) -> {k['paid_conversion_pct']['q3']:.2f}% (Q3) | **{k['paid_conversion_pct']['delta_pp']:+.2f} pp**",
        f"- **Partner Referral Payouts (Q3):** ${k['net_contribution']['payouts_q3']:,.2f}",
        "",
        "## 2. Revenue Forensics Bridge (Q2 -> Q3)",
        "| Bridge Component | Amount (USD) | % of Q2 Net |",
        "| --- | ---: | ---: |",
    ]
    for step in forensics["waterfall"]:
        lines.append(f"| {step['step']} | ${step['amount']:+,.2f} | {step['pct_of_q2']:+.2f}% |")
    lines.extend(
        [
            "",
            f"- **Bridge Reconciliation Verified:** {f_sum['reconciled']}",
            f"- **Explicit Unexplained Remainder:** ${f_sum['unexplained_remainder']:+,.2f} ({f_sum['unexplained_pct_of_q2']:+.2f}% of Q2 net revenue)",
            "",
            "## 3. Initiative Impact Evaluation",
        ]
    )
    for init in lab["initiatives"]:
        lines.extend(
            [
                f"### {init['name']} — Recommendation: **{init['recommendation']}**",
                f"- **Summary:** {init['headline']}",
                f"- **Statistical Method:** {init['statistical_method']}",
                f"- **Uncertainty:** {init['uncertainty']}",
                "",
            ]
        )

    lines.extend(
        [
            "## 4. Persistent Decision Register",
            "| Initiative | Action | Status | Owner | Rationale |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for d in evidence["decisions"]:
        lines.append(
            f"| {d['initiative_name']} | {d['recommended_action']} | {d['decision_status']} | {d['owner']} | {d['rationale']} |"
        )
    return "\n".join(lines)
