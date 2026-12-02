import json
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse

from .. import config
from ..analytics.evidence import generate_markdown_report, get_evidence_center_payload
from ..auth import format_actor, get_current_user, require_roles
from ..database import get_active_dataset, record_audit_event, sqlite_cursor
from ..models import DecisionCreateUpdate, DecisionStatusUpdate

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


def _serialize_decision(row) -> dict:
    item = dict(row)
    item["evidence_summary"] = json.loads(item.pop("evidence_summary_json"))
    return item


@router.get("")
def get_evidence(_current_user: dict = Depends(get_current_user)):
    return get_evidence_center_payload(config.DB_PATH)


@router.post("/decisions")
def create_decision(
    payload: DecisionCreateUpdate,
    current_user: dict = Depends(require_roles("analyst", "admin")),
):
    if payload.decision_status != "PROPOSED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="New decisions must enter with status PROPOSED; only VP Finance / Manager can mark IN_REVIEW or APPROVED.",
        )

    now = datetime.now(timezone.utc).isoformat()
    dec_id = f"dec_{uuid.uuid4().hex[:10]}"
    actor_label = format_actor(current_user)
    owner_name = payload.owner or current_user["full_name"]
    evidence_summary = {
        "source": "manual_decision_entry",
        "proposed_by_user_id": current_user["user_id"],
        "proposed_by_email": current_user["email"],
    }

    with sqlite_cursor(config.DB_PATH) as conn:
        ds = get_active_dataset(conn)
        if ds is None:
            raise HTTPException(status_code=400, detail="No active dataset.")
        ds_id = ds["dataset_id"]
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
                payload.initiative_key,
                payload.initiative_name,
                payload.recommended_action,
                "PROPOSED",
                owner_name,
                payload.rationale,
                json.dumps(evidence_summary),
                now,
                now,
                actor_label,
                actor_label,
            ),
        )
        row = conn.execute(
            "SELECT * FROM decision_records WHERE decision_id = ?", (dec_id,)
        ).fetchone()
        audit_event = record_audit_event(
            conn,
            event_type="decision_created",
            summary=f"Proposed decision for {payload.initiative_name}: {payload.recommended_action}",
            details={
                "decision_id": dec_id,
                "owner": owner_name,
                "user_id": current_user["user_id"],
                "user_email": current_user["email"],
                "role": current_user["role"],
            },
            dataset_id=ds_id,
            actor=actor_label,
        )
    return {"decision": _serialize_decision(row), "audit_event": audit_event}


@router.patch("/decisions/{decision_id}")
def update_decision(
    decision_id: str,
    payload: DecisionStatusUpdate,
    current_user: dict = Depends(require_roles("vp_finance")),
):
    now = datetime.now(timezone.utc).isoformat()
    actor_label = format_actor(current_user)

    with sqlite_cursor(config.DB_PATH) as conn:
        existing = conn.execute(
            "SELECT * FROM decision_records WHERE decision_id = ?", (decision_id,)
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Decision record not found.")

        new_action = payload.recommended_action or existing["recommended_action"]
        new_owner = payload.owner or existing["owner"]
        new_rationale = payload.rationale or existing["rationale"]

        conn.execute(
            """
            UPDATE decision_records
            SET decision_status = ?, recommended_action = ?, owner = ?, rationale = ?, updated_at = ?, updated_by = ?
            WHERE decision_id = ?
            """,
            (
                payload.decision_status,
                new_action,
                new_owner,
                new_rationale,
                now,
                actor_label,
                decision_id,
            ),
        )
        updated_row = conn.execute(
            "SELECT * FROM decision_records WHERE decision_id = ?", (decision_id,)
        ).fetchone()
        audit_event = record_audit_event(
            conn,
            event_type="decision_updated",
            summary=f"Updated {existing['initiative_name']} -> {new_action} ({payload.decision_status})",
            details={
                "decision_id": decision_id,
                "previous_status": existing["decision_status"],
                "new_status": payload.decision_status,
                "recommended_action": new_action,
                "user_id": current_user["user_id"],
                "user_email": current_user["email"],
                "role": current_user["role"],
            },
            dataset_id=existing["dataset_id"],
            actor=actor_label,
        )
    return {"decision": _serialize_decision(updated_row), "audit_event": audit_event}


@router.get("/report/export")
def export_report(
    format: str = "markdown",
    current_user: dict = Depends(get_current_user),
):
    actor_label = format_actor(current_user)
    with sqlite_cursor(config.DB_PATH) as conn:
        ds = get_active_dataset(conn)
        record_audit_event(
            conn,
            event_type="report_exported",
            summary=f"Exported executive report ({format})",
            details={
                "format": format,
                "user_id": current_user["user_id"],
                "user_email": current_user["email"],
                "role": current_user["role"],
            },
            dataset_id=ds["dataset_id"] if ds else None,
            actor=actor_label,
        )
    if format == "json":
        from ..analytics.executive import compute_executive_overview
        from ..analytics.forensics import compute_revenue_forensics
        from ..analytics.initiatives import compute_initiatives_lab

        return {
            "overview": compute_executive_overview(config.DB_PATH),
            "forensics": compute_revenue_forensics(config.DB_PATH),
            "initiatives": compute_initiatives_lab(config.DB_PATH),
            "evidence": get_evidence_center_payload(config.DB_PATH),
        }

    md = generate_markdown_report(config.DB_PATH)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="revenue_intelligence_report.md"'},
    )
