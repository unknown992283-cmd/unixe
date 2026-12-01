"""Referral router."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, link_referral
from ..models import Referral, RewardTransaction, User

router = APIRouter()


@router.get("/referral")
def referral_info(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    referred = db.query(Referral).filter_by(referrer_id=user.id).all()
    earned = (
        db.query(func.coalesce(func.sum(RewardTransaction.amount), 0))
        .filter_by(user_id=user.id, type="referral")
        .scalar()
        or 0
    )
    bot = settings.BOT_USERNAME or ""
    link = f"https://t.me/{bot}?start=ref_{user.referral_code}" if bot else ""
    return {
        "code": user.referral_code,
        "link": link,
        "referred_count": len(referred),
        "earned_xp": int(earned),
    }


class ApplyRequest(BaseModel):
    code: str


@router.post("/referral/apply")
def apply_referral(payload: ApplyRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    linked = link_referral(db, user, payload.code.strip().upper())
    db.commit()
    return {"linked": linked}
