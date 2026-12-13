"""Guest-request endpoints: submit a request (AI), list them, and the staff
review actions (resolve / dismiss)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.llm import LLMClient, get_llm_client
from app.models import GuestRequestStatus
from app.schemas import GuestRequestCreate, GuestRequestOut, ResolveRequest
from app.services import guest_requests as gr

router = APIRouter(prefix="/api/guest-requests", tags=["guest-requests"])


@router.post("", response_model=GuestRequestOut, status_code=201)
def create_guest_request(
    body: GuestRequestCreate,
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm_client),
) -> GuestRequestOut:
    req, created = gr.create_guest_request(db, llm, body.room_number, body.text)
    return GuestRequestOut.of(req, created)


@router.get("", response_model=list[GuestRequestOut])
def list_guest_requests(
    status: GuestRequestStatus | None = None, db: Session = Depends(get_db)
) -> list[GuestRequestOut]:
    return [GuestRequestOut.of(r, []) for r in gr.list_guest_requests(db, status)]


@router.post("/{request_id}/resolve", response_model=GuestRequestOut)
def resolve_guest_request(
    request_id: int, body: ResolveRequest, db: Session = Depends(get_db)
) -> GuestRequestOut:
    req, created = gr.resolve_guest_request(
        db, request_id, body.room_number, body.items
    )
    return GuestRequestOut.of(req, created)


@router.post("/{request_id}/dismiss", response_model=GuestRequestOut)
def dismiss_guest_request(
    request_id: int, db: Session = Depends(get_db)
) -> GuestRequestOut:
    return GuestRequestOut.of(gr.dismiss_guest_request(db, request_id), [])
