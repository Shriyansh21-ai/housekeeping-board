"""Cleaner endpoint — read-only list for the assign-cleaner picker."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import CleanerRead
from app.services import housekeeping as hk

router = APIRouter(prefix="/api/cleaners", tags=["cleaners"])


@router.get("", response_model=list[CleanerRead])
def list_cleaners(db: Session = Depends(get_db)) -> list[CleanerRead]:
    return [CleanerRead.model_validate(c) for c in hk.list_cleaners(db)]
