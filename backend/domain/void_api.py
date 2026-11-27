from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.access import allow
from core.db import transaction
from domain.voids import day_voids, void_meter

router = APIRouter(prefix="/meter-voids", tags=["测光作废"])


class MeterVoid(BaseModel):
    day: date
    meter_tag: str = Field(min_length=2, max_length=40)


@router.post("")
def void_readings(body: MeterVoid, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return void_meter(conn, body.day, body.meter_tag, user["id"])


@router.get("")
def list_voids(day: date, _user=Depends(allow())):
    with transaction() as conn:
        return {"day": day, "voids": day_voids(conn, day)}
