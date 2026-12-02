from __future__ import annotations

import io
from pathlib import Path
import sqlite3
import pandas as pd

from .data_generator import load_frames_into_sqlite


REQUIRED_COLUMNS = {
    "workspaces": {
        "workspace_id",
        "signup_date",
        "quarter",
        "country",
        "region",
        "acquisition_channel",
        "onboarding_variant",
        "retained_30d",
        "converted_paid",
        "plan_tier",
        "is_cancelled",
    },
    "invoices": {
        "invoice_id",
        "workspace_id",
        "billing_date",
        "billing_month",
        "quarter",
        "country",
        "region",
        "plan_tier",
        "list_price",
        "discount_amount",
        "gross_billed",
        "refund_amount",
        "payment_failed_amount",
        "net_revenue",
        "status",
    },
    "referral_payouts": {
        "payout_id",
        "workspace_id",
        "partner_id",
        "payout_date",
        "payout_amount",
        "status",
    },
}

OPTIONAL_DEFAULTS = {
    "workspaces": {
        "partner_id": None,
        "in_onboarding_experiment": 0,
        "experiment_cohort": None,
        "cancellation_date": None,
        "cancellation_reason": None,
    },
    "invoices": {
        "is_renewal": 0,
        "price_change_applied": 0,
    },
    "referral_payouts": {},
}


class IngestionValidationError(ValueError):
    """Raised when uploaded CSV or Parquet files fail schema or type checks."""


def read_tabular_bytes(filename: str, raw_bytes: bytes) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    buf = io.BytesIO(raw_bytes)
    try:
        if suffix == ".csv":
            return pd.read_csv(buf)
        if suffix in (".parquet", ".pq"):
            return pd.read_parquet(buf)
    except Exception as exc:
        raise IngestionValidationError(f"Failed to parse '{filename}': {exc}") from exc
    raise IngestionValidationError(
        f"Unsupported file extension '{suffix}' for '{filename}'. Upload .csv or .parquet files."
    )


def validate_and_normalize_frame(table_name: str, df: pd.DataFrame) -> pd.DataFrame:
    if df.empty and table_name != "referral_payouts":
        raise IngestionValidationError(f"Table '{table_name}' cannot be empty.")

    missing = REQUIRED_COLUMNS[table_name] - set(df.columns)
    if missing:
        raise IngestionValidationError(
            f"Table '{table_name}' is missing required columns: {sorted(missing)}"
        )

    out = df.copy()
    for col, default in OPTIONAL_DEFAULTS[table_name].items():
        if col not in out.columns:
            out[col] = default

    if table_name == "workspaces":
        for int_col in ("in_onboarding_experiment", "retained_30d", "converted_paid", "is_cancelled"):
            out[int_col] = pd.to_numeric(out[int_col], errors="raise").astype(int)
    elif table_name == "invoices":
        for float_col in (
            "list_price",
            "discount_amount",
            "gross_billed",
            "refund_amount",
            "payment_failed_amount",
            "net_revenue",
        ):
            out[float_col] = pd.to_numeric(out[float_col], errors="raise").astype(float)
        for int_col in ("is_renewal", "price_change_applied"):
            out[int_col] = pd.to_numeric(out[int_col], errors="raise").astype(int)
    elif table_name == "referral_payouts":
        if not out.empty:
            out["payout_amount"] = pd.to_numeric(out["payout_amount"], errors="raise").astype(float)

    allowed_cols = list(REQUIRED_COLUMNS[table_name] | set(OPTIONAL_DEFAULTS[table_name].keys()))
    return out[allowed_cols]


def ingest_uploaded_dataset(
    conn: sqlite3.Connection,
    dataset_name: str,
    workspaces_file: tuple[str, bytes],
    invoices_file: tuple[str, bytes],
    referrals_file: tuple[str, bytes] | None = None,
    notes: str = "Uploaded CSV/Parquet dataset",
    actor: str = "user_upload",
) -> str:
    ws_df = validate_and_normalize_frame("workspaces", read_tabular_bytes(*workspaces_file))
    inv_df = validate_and_normalize_frame("invoices", read_tabular_bytes(*invoices_file))

    if referrals_file is not None:
        ref_df = validate_and_normalize_frame("referral_payouts", read_tabular_bytes(*referrals_file))
    else:
        ref_df = pd.DataFrame(columns=list(REQUIRED_COLUMNS["referral_payouts"]))

    frames = {
        "workspaces": ws_df,
        "invoices": inv_df,
        "referral_payouts": ref_df,
    }
    return load_frames_into_sqlite(
        conn,
        frames,
        name=dataset_name.strip() or "Uploaded Dataset",
        source_type="uploaded_csv_parquet",
        is_synthetic=False,
        notes=notes,
        actor=actor,
    )
