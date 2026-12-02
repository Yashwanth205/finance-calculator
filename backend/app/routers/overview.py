from fastapi import APIRouter, Depends

from .. import config
from ..analytics.executive import compute_executive_overview
from ..auth import get_current_user

router = APIRouter(prefix="/api/overview", tags=["overview"])


@router.get("")
def get_overview(_current_user: dict = Depends(get_current_user)):
    return compute_executive_overview(config.DB_PATH)
