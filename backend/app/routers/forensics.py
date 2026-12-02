from fastapi import APIRouter, Depends

from .. import config
from ..analytics.forensics import compute_revenue_forensics
from ..auth import get_current_user

router = APIRouter(prefix="/api/forensics", tags=["forensics"])


@router.get("")
def get_forensics(_current_user: dict = Depends(get_current_user)):
    return compute_revenue_forensics(config.DB_PATH)
