from pathlib import Path
from fastapi.testclient import TestClient

from backend.app import config
from backend.app.analytics.evidence import ensure_initial_decisions_for_dataset
from backend.app.auth import ensure_default_users_seeded
from backend.app.data_generator import ensure_synthetic_demo_seeded
from backend.app.database import init_db, sqlite_cursor
from backend.app.main import app


def _make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    test_db = tmp_path / "rbac_test.db"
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
    return TestClient(app), test_db


def test_register_login_logout_and_token_revocation(tmp_path: Path, monkeypatch):
    client, db_path = _make_client(tmp_path, monkeypatch)

    reg = client.post(
        "/api/auth/register",
        json={
            "email": "new.analyst@company.com",
            "full_name": "Sam Rivera",
            "password": "StrongPassword99!",
        },
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["user"]["role"] == "analyst"
    token = reg_body["access_token"]

    # Password is stored hashed with scrypt, never plaintext
    with sqlite_cursor(db_path) as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("new.analyst@company.com",)
        ).fetchone()
        assert row["password_hash"].startswith("scrypt$")
        assert "StrongPassword99!" not in row["password_hash"]

    # Duplicate registration rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "new.analyst@company.com",
            "full_name": "Sam Rivera",
            "password": "StrongPassword99!",
        },
    )
    assert dup.status_code == 409

    # /me works with bearer token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # Logout revokes token
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.get("/api/overview", headers=headers).status_code == 401


def test_rbac_matrix_enforced_on_backend(tmp_path: Path, monkeypatch):
    client, _ = _make_client(tmp_path, monkeypatch)

    admin_tok = client.post(
        "/api/auth/login", json={"email": "admin@revintel.local", "password": "AdminDemo123!"}
    ).json()["access_token"]
    analyst_tok = client.post(
        "/api/auth/login", json={"email": "analyst@revintel.local", "password": "AnalystDemo123!"}
    ).json()["access_token"]
    vp_tok = client.post(
        "/api/auth/login", json={"email": "vpfinance@revintel.local", "password": "FinanceDemo123!"}
    ).json()["access_token"]

    admin_h = {"Authorization": f"Bearer {admin_tok}"}
    analyst_h = {"Authorization": f"Bearer {analyst_tok}"}
    vp_h = {"Authorization": f"Bearer {vp_tok}"}

    # 1. User management: Admin allowed, Analyst & VP Finance blocked
    assert client.get("/api/auth/users", headers=admin_h).status_code == 200
    assert client.get("/api/auth/users", headers=analyst_h).status_code == 403
    assert client.get("/api/auth/users", headers=vp_h).status_code == 403

    # 2. Dataset management: Admin allowed, Analyst & VP Finance blocked
    assert client.post("/api/datasets/reset-synthetic", headers=analyst_h).status_code == 403
    assert client.post("/api/datasets/reset-synthetic", headers=vp_h).status_code == 403

    # 3. Scenario simulator: Analyst & Admin allowed, VP Finance blocked
    sim_payload = {"eu_price_change_pct": 5.0}
    assert client.post("/api/simulator/run", json=sim_payload, headers=analyst_h).status_code == 200
    assert client.post("/api/simulator/run", json=sim_payload, headers=admin_h).status_code == 200
    assert client.post("/api/simulator/run", json=sim_payload, headers=vp_h).status_code == 403

    # 4. Proposing decisions: Analyst cannot skip straight to APPROVED; VP Finance cannot propose
    bad_prop = client.post(
        "/api/evidence/decisions",
        json={
            "initiative_key": "custom",
            "initiative_name": "Bypass Attempt",
            "recommended_action": "KEEP",
            "decision_status": "APPROVED",
            "rationale": "Trying to self-approve as analyst.",
        },
        headers=analyst_h,
    )
    assert bad_prop.status_code == 403

    vp_prop = client.post(
        "/api/evidence/decisions",
        json={
            "initiative_key": "custom",
            "initiative_name": "VP Proposal",
            "recommended_action": "KEEP",
            "decision_status": "PROPOSED",
            "rationale": "Testing VP Finance proposal restriction.",
        },
        headers=vp_h,
    )
    assert vp_prop.status_code == 403

    # 5. Admin promotes a newly registered user to vp_finance, then that user can approve decisions
    reg = client.post(
        "/api/auth/register",
        json={"email": "manager@company.com", "full_name": "Dana Brooks", "password": "ManagerPass123!"},
    ).json()
    new_uid = reg["user"]["user_id"]
    new_h = {"Authorization": f"Bearer {reg['access_token']}"}

    ev = client.get("/api/evidence", headers=admin_h).json()
    dec_id = ev["decisions"][0]["decision_id"]

    # Before promotion -> 403
    assert client.patch(f"/api/evidence/decisions/{dec_id}", json={"decision_status": "IN_REVIEW"}, headers=new_h).status_code == 403

    # Admin updates role -> vp_finance
    role_res = client.patch(f"/api/auth/users/{new_uid}/role", json={"role": "vp_finance"}, headers=admin_h)
    assert role_res.status_code == 200
    assert role_res.json()["user"]["role"] == "vp_finance"

    # After promotion -> 200 and records Dana Brooks in audit trail
    app_res = client.patch(f"/api/evidence/decisions/{dec_id}", json={"decision_status": "IN_REVIEW"}, headers=new_h)
    assert app_res.status_code == 200
    assert app_res.json()["audit_event"]["actor"] == "Dana Brooks (VP Finance / Manager)"


def test_existing_sqlite_data_preserved_on_migration(tmp_path: Path, monkeypatch):
    client, db_path = _make_client(tmp_path, monkeypatch)
    vp_tok = client.post(
        "/api/auth/login", json={"email": "vpfinance@revintel.local", "password": "FinanceDemo123!"}
    ).json()["access_token"]
    vp_h = {"Authorization": f"Bearer {vp_tok}"}

    before_ev = client.get("/api/evidence", headers=vp_h).json()
    before_dec_count = len(before_ev["decisions"])
    before_audit_count = len(before_ev["audit_logs"])
    assert before_dec_count >= 3

    # Re-run init_db & seeders (simulating restart over existing DB)
    init_db(db_path)
    with sqlite_cursor(db_path) as conn:
        ensure_synthetic_demo_seeded(conn)
        ensure_default_users_seeded(conn)

    after_ev = client.get("/api/evidence", headers=vp_h).json()
    assert len(after_ev["decisions"]) == before_dec_count
    assert len(after_ev["audit_logs"]) >= before_audit_count
