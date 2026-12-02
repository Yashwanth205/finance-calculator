import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import config
from ..analytics.evidence import ensure_initial_decisions_for_dataset
from ..auth import format_actor, get_current_user, require_roles
from ..data_generator import export_synthetic_files, generate_synthetic_demo_frames, load_frames_into_sqlite
from ..database import get_active_dataset, record_audit_event, sqlite_cursor
from ..ingestion import IngestionValidationError, ingest_uploaded_dataset

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.get("")
def list_datasets(_current_user: dict = Depends(get_current_user)):
    with sqlite_cursor(config.DB_PATH) as conn:
        rows = conn.execute("SELECT * FROM datasets ORDER BY created_at DESC").fetchall()
        items = []
        for r in rows:
            item = dict(r)
            item["is_synthetic"] = bool(item["is_synthetic"])
            item["is_active"] = bool(item["is_active"])
            item["row_counts"] = json.loads(item.pop("row_counts_json"))
            items.append(item)
        return {"datasets": items, "active": get_active_dataset(conn)}


@router.post("/import")
async def import_dataset(
    dataset_name: str = Form(...),
    notes: str = Form("Imported CSV/Parquet dataset"),
    workspaces_file: UploadFile = File(...),
    invoices_file: UploadFile = File(...),
    referrals_file: UploadFile | None = File(default=None),
    current_user: dict = Depends(require_roles("admin")),
):
    ws_bytes = await workspaces_file.read()
    inv_bytes = await invoices_file.read()
    ref_payload = None
    if referrals_file is not None and referrals_file.filename:
        ref_payload = (referrals_file.filename, await referrals_file.read())

    actor_label = format_actor(current_user)
    try:
        with sqlite_cursor(config.DB_PATH) as conn:
            dataset_id = ingest_uploaded_dataset(
                conn,
                dataset_name=dataset_name,
                workspaces_file=(workspaces_file.filename or "workspaces.csv", ws_bytes),
                invoices_file=(invoices_file.filename or "invoices.csv", inv_bytes),
                referrals_file=ref_payload,
                notes=notes,
                actor=actor_label,
            )
        with sqlite_cursor(config.DB_PATH) as conn:
            ensure_initial_decisions_for_dataset(conn, config.DB_PATH)
            active = get_active_dataset(conn)
    except IngestionValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Import failed: {exc}") from exc

    return {"status": "imported", "dataset_id": dataset_id, "active": active}


@router.post("/{dataset_id}/activate")
def activate_dataset(
    dataset_id: str,
    current_user: dict = Depends(require_roles("admin")),
):
    actor_label = format_actor(current_user)
    with sqlite_cursor(config.DB_PATH) as conn:
        row = conn.execute("SELECT * FROM datasets WHERE dataset_id = ?", (dataset_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        conn.execute("UPDATE datasets SET is_active = 0")
        conn.execute("UPDATE datasets SET is_active = 1 WHERE dataset_id = ?", (dataset_id,))
        record_audit_event(
            conn,
            event_type="dataset_activated",
            summary=f"Switched active dataset to '{row['name']}'",
            details={"dataset_id": dataset_id, "user_id": current_user["user_id"]},
            dataset_id=dataset_id,
            actor=actor_label,
        )
    with sqlite_cursor(config.DB_PATH) as conn:
        ensure_initial_decisions_for_dataset(conn, config.DB_PATH)
        return {"active": get_active_dataset(conn)}


@router.post("/reset-synthetic")
def reset_synthetic_demo(current_user: dict = Depends(require_roles("admin"))):
    frames = generate_synthetic_demo_frames()
    export_synthetic_files(frames)
    actor_label = format_actor(current_user)
    with sqlite_cursor(config.DB_PATH) as conn:
        ds_id = load_frames_into_sqlite(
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
            actor=actor_label,
        )
    with sqlite_cursor(config.DB_PATH) as conn:
        ensure_initial_decisions_for_dataset(conn, config.DB_PATH)
        return {"dataset_id": ds_id, "active": get_active_dataset(conn)}
