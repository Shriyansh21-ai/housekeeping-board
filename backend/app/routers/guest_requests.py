"""Guest-request endpoints: submit a request (AI), list them, and the staff
review actions (resolve / dismiss)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import RateLimited
from app.llm import LLMClient, get_llm_client
from app.models import GuestRequestStatus
from app.ratelimit import DailyCallBudget
from app.schemas import GuestRequestCreate, GuestRequestOut, ResolveRequest
from app.services import guest_requests as gr

router = APIRouter(prefix="/api/guest-requests", tags=["guest-requests"])


def _enforce_rate_limit(request: Request) -> None:
    """Per-IP rate limit, applied ONLY to the guest-request POST. A rejected
    request is never saved; the client keeps its typed text and sees the message."""
    limiter = request.app.state.rate_limiter
    client_ip = request.client.host if request.client else "unknown"
    decision = limiter.check(client_ip)
    if not decision.allowed:
        raise RateLimited(retry_after=decision.retry_after)


def _get_budget(request: Request) -> DailyCallBudget:
    return request.app.state.llm_budget


@router.post(
    "",
    response_model=GuestRequestOut,
    status_code=201,
    dependencies=[Depends(_enforce_rate_limit)],
)
def create_guest_request(
    body: GuestRequestCreate,
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm_client),
    budget: DailyCallBudget = Depends(_get_budget),
) -> GuestRequestOut:
    req, created = gr.create_guest_request(
        db, llm, body.room_number, body.text, budget=budget
    )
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
