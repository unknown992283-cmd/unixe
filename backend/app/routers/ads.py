"""Ads routers: create a session (ymid), check status, history."""
from __future__ import annotations

import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db, get_setting_int
from ..deps import require_not_banned
from ..models import AdSession, User
from ..monetag import credited_today_count

router = APIRouter()


class SessionRequest(BaseModel):
    placement: str | None = None


def _new_ymid(telegram_id: int) -> str:
    # Allowed chars only: [A-Za-z0-9._-]
    return f"u{telegram_id}-{int(time.time())}-{secrets.token_hex(4)}"


@router.post("/ads/session")
def create_ad_session(
    payload: SessionRequest,
    user: User = Depends(require_not_banned),
    db: Session = Depends(get_db),
):
    daily_limit = get_setting_int(db, "daily_earn_limit", 20)
    if credited_today_count(db, user.id) >= daily_limit:
        raise HTTPException(status_code=429, detail="daily earn limit reached — come back tomorrow")
    session = AdSession(ymid=_new_ymid(user.telegram_id), user_id=user.id, placement=payload.placement)
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id, "ymid": session.ymid}


@router.get("/ads/status/{ymid}")
def ad_status(ymid: str, user: User = Depends(require_not_banned), db: Session = Depends(get_db)):
    session = db.query(AdSession).filter_by(ymid=ymid).first()
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="ad session not found")
    return {"ymid": session.ymid, "status": session.status, "xp_credited": session.xp_credited}


@router.get("/ads/history")
def ad_history(
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_not_banned),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AdSession)
        .filter_by(user_id=user.id)
        .order_by(AdSession.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "sessions": [
            {
                "ymid": s.ymid,
                "placement": s.placement,
                "status": s.status,
                "xp_credited": s.xp_credited,
                "created_at": s.created_at.isoformat(),
            }
            for s in rows
        ]
    }
