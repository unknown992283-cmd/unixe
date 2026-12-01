"""Small read helpers shared by bot handlers (kept out of db.py to avoid
circular imports)."""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import func
from sqlalchemy.orm import Session

from .db import PremiumSubscription, Referral, RewardTransaction


def _as_aware(dt: _dt.datetime | None) -> _dt.datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=_dt.timezone.utc)
    return dt


def active_premium_for(db: Session, telegram_id: int) -> PremiumSubscription | None:
    from .db import User

    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    if user is None:
        return None
    now = _dt.datetime.now(_dt.timezone.utc)
    sub = (
        db.query(PremiumSubscription)
        .filter_by(user_id=user.id, active=True)
        .order_by(PremiumSubscription.expires_at.desc())
        .first()
    )
    if sub and _as_aware(sub.expires_at) is not None and _as_aware(sub.expires_at) <= now:
        sub.active = False
        db.commit()
        return None
    return sub


def referral_stats(db: Session, user_id: int) -> tuple[int, int]:
    count = db.query(func.count(Referral.id)).filter_by(referrer_id=user_id).scalar() or 0
    earned = (
        db.query(func.coalesce(func.sum(RewardTransaction.amount), 0))
        .filter_by(user_id=user_id, type="referral")
        .scalar()
        or 0
    )
    return int(count), int(earned)


def last_transactions(db: Session, user_id: int, limit: int = 10) -> list[RewardTransaction]:
    return (
        db.query(RewardTransaction)
        .filter_by(user_id=user_id)
        .order_by(RewardTransaction.created_at.desc())
        .limit(limit)
        .all()
    )
