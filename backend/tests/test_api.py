import io
from pathlib import Path
import pandas as pd
from fastapi.testclient import TestClient

from backend.app import config
from backend.app.analytics.evidence import ensure_initial_decisions_for_dataset
from backend.app.auth import ensure_default_users_seeded
from backend.app.data_generator import ensure_synthetic_demo_seeded
from backend.app.database import init_db, sqlite_cursor
from backend.app.main import app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "api_test.db"
    monkeypatch.setattr(config, "DB_PATH", test_db)

    import backend.app.database as db_mod
    import backend.app.main as main_mod
    import backend.app.auth as auth_mod
    import backend.app.analytics.common as common_mod
    import backend.app.analytics.executive as exec_mod
    import backend.app.analytics.forensics as for_mod
    import backend.app.analytics.customers as cust_mod
    import backend.app.analytics.initiatives as init_mod
    import backend.app.analytics.simulator as sim_mod
    import backend.app.analytics.evidence as ev_mod

    for mod in (db_mod, main_mod, auth_mod, common_mod, exec_mod, for_mod, cust_mod, init_mod, sim_mod, ev_mod):
        if hasattr(mod, "DB_PATH"):
            monkeypatch.setattr(mod, "DB_PATH", test_db)

    init_db(test_db)
    with sqlite_cursor(test_db) as conn:
        ensure_synthetic_demo_seeded(conn)
        ensure_default_users_seeded(conn)
    with sqlite_cursor(test_db) as conn:
        ensure_initial_decisions_for_dataset(conn, test_db)
    return TestClient(app)


def _auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_core_get_endpoints_require_auth_and_work_when_authenticated(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/overview").status_code == 401

    headers = _auth_header(client, "analyst@revintel.local", "AnalystDemo123!")
    assert client.get("/api/overview", headers=headers).status_code == 200
    assert client.get("/api/forensics", headers=headers).status_code == 200
    assert client.get("/api/customers", headers=headers).status_code == 200
    assert client.get("/api/initiatives", headers=headers).status_code == 200
    assert client.get("/api/evidence", headers=headers).status_code == 200


def test_simulator_validation_and_audit(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    headers = _auth_header(client, "analyst@revintel.local", "AnalystDemo123!")

    bad = client.post("/api/simulator/run", json={"eu_price_change_pct": 999}, headers=headers)
    assert bad.status_code == 422

    ok = client.post(
        "/api/simulator/run?log_audit=true",
        json={
            "eu_price_change_pct": 5.0,
            "eu_price_elasticity": -1.2,
            "referral_bounty_usd": 30.0,
            "referral_min_paid_days": 60,
            "onboarding_rollout_pct": 100.0,
            "payment_retry_recovery_pct": 40.0,
        },
        headers=headers,
    )
    assert ok.status_code == 200
    assert ok.json()["audit_event"]["actor"] == "Jordan Lee (Analyst)"

    ev = client.get("/api/evidence", headers=headers).json()
    assert any(a["event_type"] == "scenario_simulated" and a["actor"] == "Jordan Lee (Analyst)" for a in ev["audit_logs"])


def test_decision_workflow_rbac_and_lightweight_response(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    analyst_headers = _auth_header(client, "analyst@revintel.local", "AnalystDemo123!")
    vp_headers = _auth_header(client, "vpfinance@revintel.local", "FinanceDemo123!")

    created = client.post(
        "/api/evidence/decisions",
        json={
            "initiative_key": "custom",
            "initiative_name": "Smart Dunning Rollout",
            "recommended_action": "KEEP",
            "decision_status": "PROPOSED",
            "rationale": "Recover failed EU renewals before hard cancellation.",
        },
        headers=analyst_headers,
    )
    assert created.status_code == 200
    body = created.json()
    assert "decision" in body and "audit_event" in body
    assert body["decision"]["created_by"] == "Jordan Lee (Analyst)"
    dec_id = body["decision"]["decision_id"]

    # Analyst cannot approve
    forbidden_patch = client.patch(
        f"/api/evidence/decisions/{dec_id}",
        json={"decision_status": "APPROVED"},
        headers=analyst_headers,
    )
    assert forbidden_patch.status_code == 403

    # VP Finance approves -> returns targeted decision + audit_event
    patched = client.patch(
        f"/api/evidence/decisions/{dec_id}",
        json={"decision_status": "APPROVED"},
        headers=vp_headers,
    )
    assert patched.status_code == 200
    p_body = patched.json()
    assert p_body["decision"]["decision_status"] == "APPROVED"
    assert p_body["decision"]["updated_by"] == "Taylor Chen (VP Finance / Manager)"
    assert p_body["audit_event"]["actor"] == "Taylor Chen (VP Finance / Manager)"

    md_resp = client.get("/api/evidence/report/export?format=markdown", headers=vp_headers)
    assert md_resp.status_code == 200
    assert "SYNTHETIC DEMONSTRATION DATA" in md_resp.text


def test_csv_and_parquet_import_admin_only(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    admin_headers = _auth_header(client, "admin@revintel.local", "AdminDemo123!")
    analyst_headers = _auth_header(client, "analyst@revintel.local", "AnalystDemo123!")

    bad_df = pd.DataFrame([{"workspace_id": "w1"}])

    # Non-admin blocked from dataset import
    non_admin_resp = client.post(
        "/api/datasets/import",
        data={"dataset_name": "Unauthorized Upload"},
        files={
            "workspaces_file": ("ws.csv", bad_df.to_csv(index=False).encode(), "text/csv"),
            "invoices_file": ("inv.csv", bad_df.to_csv(index=False).encode(), "text/csv"),
        },
        headers=analyst_headers,
    )
    assert non_admin_resp.status_code == 403

    # Invalid CSV missing required columns -> 422 for admin
    bad_resp = client.post(
        "/api/datasets/import",
        data={"dataset_name": "Bad Upload"},
        files={
            "workspaces_file": ("ws.csv", bad_df.to_csv(index=False).encode(), "text/csv"),
            "invoices_file": ("inv.csv", bad_df.to_csv(index=False).encode(), "text/csv"),
        },
        headers=admin_headers,
    )
    assert bad_resp.status_code == 422

    # Valid Parquet upload by admin
    ws_df = pd.DataFrame(
        [
            {
                "workspace_id": "w_ext_1",
                "signup_date": "2025-05-01",
                "quarter": "Q2",
                "country": "US",
                "region": "North America",
                "acquisition_channel": "organic",
                "onboarding_variant": "legacy",
                "retained_30d": 1,
                "converted_paid": 1,
                "plan_tier": "Pro",
                "is_cancelled": 0,
            },
            {
                "workspace_id": "w_ext_2",
                "signup_date": "2025-08-05",
                "quarter": "Q3",
                "country": "DE",
                "region": "Europe",
                "acquisition_channel": "partner_referral",
                "onboarding_variant": "new_flow",
                "retained_30d": 1,
                "converted_paid": 1,
                "plan_tier": "Starter",
                "is_cancelled": 0,
            },
        ]
    )
    inv_df = pd.DataFrame(
        [
            {
                "invoice_id": "i_ext_1",
                "workspace_id": "w_ext_1",
                "billing_date": "2025-05-01",
                "billing_month": "2025-05",
                "quarter": "Q2",
                "country": "US",
                "region": "North America",
                "plan_tier": "Pro",
                "list_price": 79.0,
                "discount_amount": 0.0,
                "gross_billed": 79.0,
                "refund_amount": 0.0,
                "payment_failed_amount": 0.0,
                "net_revenue": 79.0,
                "status": "paid",
            },
            {
                "invoice_id": "i_ext_2",
                "workspace_id": "w_ext_2",
                "billing_date": "2025-08-05",
                "billing_month": "2025-08",
                "quarter": "Q3",
                "country": "DE",
                "region": "Europe",
                "plan_tier": "Starter",
                "list_price": 29.0,
                "discount_amount": 0.0,
                "gross_billed": 29.0,
                "refund_amount": 0.0,
                "payment_failed_amount": 0.0,
                "net_revenue": 29.0,
                "status": "paid",
            },
        ]
    )

    ws_buf = io.BytesIO()
    inv_buf = io.BytesIO()
    ws_df.to_parquet(ws_buf, index=False)
    inv_df.to_parquet(inv_buf, index=False)

    ok_resp = client.post(
        "/api/datasets/import",
        data={"dataset_name": "External Parquet Test"},
        files={
            "workspaces_file": ("workspaces.parquet", ws_buf.getvalue(), "application/octet-stream"),
            "invoices_file": ("invoices.parquet", inv_buf.getvalue(), "application/octet-stream"),
        },
        headers=admin_headers,
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["active"]["is_synthetic"] is False
