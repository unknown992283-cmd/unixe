"""Monetag postback router — NO Bearer auth; secret query param instead."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..monetag import process_postback

router = APIRouter()


@router.get("/monetag/postback")
def monetag_postback(request: Request, db: Session = Depends(get_db)):
    # All query params are passed through verbatim (Monetag sends exactly
    # the macros configured in the zone's postback URL).
    params = dict(request.query_params)
    status, body = process_postback(db, params)
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=status, content=body)
