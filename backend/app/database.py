import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
import uuid

import duckdb

from .config import DB_PATH


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    is_synthetic INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    notes TEXT,
    row_counts_json TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS workspaces (
    workspace_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    signup_date TEXT NOT NULL,
    quarter TEXT NOT NULL,
    country TEXT NOT NULL,
    region TEXT NOT NULL,
    acquisition_channel TEXT NOT NULL,
    partner_id TEXT,
    onboarding_variant TEXT NOT NULL,
    in_onboarding_experiment INTEGER NOT NULL DEFAULT 0,
    experiment_cohort TEXT,
    retained_30d INTEGER NOT NULL DEFAULT 0,
    converted_paid INTEGER NOT NULL DEFAULT 0,
    plan_tier TEXT NOT NULL,
    is_cancelled INTEGER NOT NULL DEFAULT 0,
    cancellation_date TEXT,
    cancellation_reason TEXT,
    PRIMARY KEY (dataset_id, workspace_id)
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    billing_date TEXT NOT NULL,
    billing_month TEXT NOT NULL,
    quarter TEXT NOT NULL,
    country TEXT NOT NULL,
    region TEXT NOT NULL,
    plan_tier TEXT NOT NULL,
    list_price REAL NOT NULL,
    discount_amount REAL NOT NULL DEFAULT 0.0,
    gross_billed REAL NOT NULL,
    refund_amount REAL NOT NULL DEFAULT 0.0,
    payment_failed_amount REAL NOT NULL DEFAULT 0.0,
    net_revenue REAL NOT NULL,
    status TEXT NOT NULL,
    is_renewal INTEGER NOT NULL DEFAULT 0,
    price_change_applied INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (dataset_id, invoice_id)
);

CREATE TABLE IF NOT EXISTS referral_payouts (
    payout_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    partner_id TEXT NOT NULL,
    payout_date TEXT NOT NULL,
    payout_amount REAL NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (dataset_id, payout_id)
);

CREATE TABLE IF NOT EXISTS decision_records (
    decision_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    initiative_key TEXT NOT NULL,
    initiative_name TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    owner TEXT NOT NULL,
    rationale TEXT NOT NULL,
    evidence_summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    created_by TEXT,
    updated_by TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id TEXT PRIMARY KEY,
    dataset_id TEXT,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    summary TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'analyst', 'vp_finance')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    token_hash TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_workspaces_dataset_qtr ON workspaces (dataset_id, quarter);
CREATE INDEX IF NOT EXISTS idx_workspaces_dataset_country ON workspaces (dataset_id, country);
CREATE INDEX IF NOT EXISTS idx_invoices_dataset_qtr ON invoices (dataset_id, quarter);
CREATE INDEX IF NOT EXISTS idx_invoices_dataset_month ON invoices (dataset_id, billing_month);
CREATE INDEX IF NOT EXISTS idx_referrals_dataset ON referral_payouts (dataset_id, payout_date);
CREATE INDEX IF NOT EXISTS idx_decisions_dataset_created ON decision_records (dataset_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_token ON user_sessions (token_hash);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions (user_id);
"""


def get_sqlite_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def sqlite_cursor(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = get_sqlite_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(db_path: Path = DB_PATH) -> None:
    with sqlite_cursor(db_path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.executescript(SCHEMA_SQL)
        # Non-destructive migration for existing decision_records tables
        _ensure_column(conn, "decision_records", "created_by", "TEXT")
        _ensure_column(conn, "decision_records", "updated_by", "TEXT")


def get_duckdb_connection(db_path: Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    """Create an in-memory DuckDB connection with SQLite tables registered for analytical SQL."""
    con = duckdb.connect(":memory:")
    with sqlite_cursor(db_path) as conn:
        import pandas as pd

        for table in ("datasets", "workspaces", "invoices", "referral_payouts"):
            df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
            con.register(table, df)
    return con


def record_audit_event(
    conn: sqlite3.Connection,
    event_type: str,
    summary: str,
    details: dict,
    dataset_id: str | None = None,
    actor: str = "system",
) -> dict:
    audit_id = f"aud_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO audit_logs (audit_id, dataset_id, event_type, actor, summary, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (audit_id, dataset_id, event_type, actor, summary, json.dumps(details), now),
    )
    return {
        "audit_id": audit_id,
        "dataset_id": dataset_id,
        "event_type": event_type,
        "actor": actor,
        "summary": summary,
        "details": details,
        "created_at": now,
    }


def get_active_dataset(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute(
        "SELECT * FROM datasets WHERE is_active = 1 ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["is_synthetic"] = bool(item["is_synthetic"])
    item["is_active"] = bool(item["is_active"])
    item["row_counts"] = json.loads(item["row_counts_json"])
    return item
