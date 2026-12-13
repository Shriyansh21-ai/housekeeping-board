"""Room endpoints. Routers stay thin; rules live in services/housekeeping."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import RoomDetail, RoomOut
from app.services import guest_requests as gr
from app.services import housekeeping as hk

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomOut])
def list_rooms(db: Session = Depends(get_db)) -> list[RoomOut]:
    return [RoomOut.of(r) for r in hk.list_rooms(db)]


@router.get("/{number}", response_model=RoomDetail)
def get_room(number: str, db: Session = Depends(get_db)) -> RoomDetail:
    room = hk.get_room(db, number)
    return RoomDetail.of_detail(
        room,
        recent_tasks=hk.recent_done_tasks(db, number),
        guest_requests=gr.guest_requests_for_room(db, number),
    )


@router.post("/{number}/checkout", response_model=RoomOut)
def checkout(number: str, db: Session = Depends(get_db)) -> RoomOut:
    return RoomOut.of(hk.checkout(db, number))


@router.post("/{number}/checkin", response_model=RoomOut)
def checkin(number: str, db: Session = Depends(get_db)) -> RoomOut:
    return RoomOut.of(hk.checkin(db, number))
