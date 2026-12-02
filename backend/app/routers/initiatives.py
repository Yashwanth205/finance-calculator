from fastapi import APIRouter, Depends

from .. import config
from ..analytics.initiatives import compute_initiatives_lab
from ..auth import get_current_user

router = APIRouter(prefix="/api/initiatives", tags=["initiatives"])


@router.get("")
def get_initiatives(_current_user: dict = Depends(get_current_user)):
    return compute_initiatives_lab(config.DB_PATH)
