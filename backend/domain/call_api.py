from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from core.errors import DomainError
from domain.call_input import Recovery, Sheet
from domain.call_sheets import get_sheet, sign, cancel
from domain.recovery import recover

router = APIRouter(prefix="/call-sheets", tags=["外景通告"])


@router.post("")
def sign_sheet(body: Sheet, user=Depends(allow("admin"))):
    with transaction() as conn:
        return sign(conn, body, user["id"])


@router.get("/{sheet_id}")
def detail(sheet_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return get_sheet(conn, sheet_id)


@router.post("/{sheet_id}/cancel")
def cancel_sheet(sheet_id: int, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return cancel(conn, sheet_id)


@router.post("/{sheet_id}/recover")
def recover_sheet(sheet_id: int, body: Recovery, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return recover(conn, sheet_id, body)


@router.get("/{sheet_id}/dispatch")
def dispatch(sheet_id: int, _user=Depends(allow())):
    with transaction() as conn:
        result = get_sheet(conn, sheet_id)
        if result["sheet"]["cancelled_at"] is not None:
            raise DomainError(409, "A revoked call sheet cannot be dispatched")
        if result["sheet"]["held_at"] is not None:
            raise DomainError(409, "Dispatch is paused while the shoot day is regrouped")
        return result
