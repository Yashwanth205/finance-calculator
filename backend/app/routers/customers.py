from fastapi import APIRouter, Depends

from .. import config
from ..analytics.customers import compute_customer_intelligence
from ..auth import get_current_user

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.get("")
def get_customers(_current_user: dict = Depends(get_current_user)):
    return compute_customer_intelligence(config.DB_PATH)
