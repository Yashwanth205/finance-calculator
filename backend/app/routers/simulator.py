from fastapi import APIRouter, Depends

from .. import config
from ..analytics.simulator import run_scenario_simulation
from ..auth import format_actor, require_roles
from ..database import get_active_dataset, record_audit_event, sqlite_cursor
from ..models import ScenarioInput

router = APIRouter(prefix="/api/simulator", tags=["simulator"])


@router.post("/run")
def simulate_scenario(
    payload: ScenarioInput,
    log_audit: bool = False,
    current_user: dict = Depends(require_roles("analyst", "admin")),
):
    result = run_scenario_simulation(payload, config.DB_PATH)
    if log_audit:
        with sqlite_cursor(config.DB_PATH) as conn:
            ds = get_active_dataset(conn)
            audit_event = record_audit_event(
                conn,
                event_type="scenario_simulated",
                summary=f"Saved scenario simulation (EU price {payload.eu_price_change_pct:+.1f}%, bounty ${payload.referral_bounty_usd:.0f})",
                details={
                    "inputs": payload.model_dump(),
                    "modeled_q3_net_revenue": result["modeled_outcome"]["q3_net_revenue"],
                    "modeled_q3_net_contribution": result["modeled_outcome"]["q3_net_contribution"],
                    "user_id": current_user["user_id"],
                    "user_email": current_user["email"],
                    "role": current_user["role"],
                },
                dataset_id=ds["dataset_id"] if ds else None,
                actor=format_actor(current_user),
            )
            result["audit_event"] = audit_event
    return result
