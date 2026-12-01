"""Shared helpers: auth dependencies, user upsert, balance locking, serializers."""
from __future__ import annotations

import datetime as _dt
import secrets
import string

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db, get_setting_int
from .models import Balance, BannedUser, PremiumSubscription, Referral, User
from .security import decode_access_token

REFERRAL_CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_referral_code() -> str:
    return "".join(secrets.choice(REFERRAL_CODE_ALPHABET) for _ in range(8))


def get_or_create_balance(db: Session, user_id: int) -> Balance:
    balance = db.query(Balance).filter_by(user_id=user_id).first()
    if balance is None:
        balance = Balance(user_id=user_id)
        db.add(balance)
        db.flush()
    return balance


def lock_balance(db: Session, user_id: int) -> Balance:
    """Fetch a balance row for update. Postgres uses SELECT ... FOR UPDATE;
    SQLite has no row locks, so the surrounding transaction serializes it."""
    q = db.query(Balance).filter_by(user_id=user_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        q = q.with_for_update()
    balance = q.first()
    if balance is None:
        balance = Balance(user_id=user_id)
        db.add(balance)
        db.flush()
    return balance


def upsert_user(db: Session, tg_user: dict, start_param: str | None = None) -> User:
    """Create or update a user from Telegram user JSON. On first registration
    only, link a referrer from start_param `ref_<CODE>` and reward them."""
    telegram_id = int(tg_user["id"])
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    is_new = user is None
    if is_new:
        user = User(
            telegram_id=telegram_id,
            referral_code=generate_referral_code(),
            is_admin=telegram_id in settings.admin_ids,
        )
        db.add(user)
        db.flush()
    user.username = tg_user.get("username")
    user.first_name = tg_user.get("first_name")
    user.last_name = tg_user.get("last_name")
    user.photo_url = tg_user.get("photo_url")
    user.language_code = tg_user.get("language_code")
    user.last_active_at = _dt.datetime.now(_dt.timezone.utc)
    get_or_create_balance(db, user.id)

    if is_new and start_param and start_param.startswith("ref_"):
        link_referral(db, user, start_param[4:])
    db.commit()
    db.refresh(user)
    return user


def link_referral(db: Session, user: User, code: str) -> bool:
    """Link `user` to the referrer owning `code`. Idempotent; only if the
    user has no referrer yet and the code is not their own. Returns True if
    a new link was created (and the referrer rewarded)."""
    if user.referred_by_id is not None:
        return False
    referrer = db.query(User).filter_by(referral_code=code).first()
    if referrer is None or referrer.id == user.id:
        return False
    if db.query(Referral).filter_by(referred_id=user.id).first() is not None:
        return False
    reward_xp = get_setting_int(db, "referral_reward_xp", 50)
    user.referred_by_id = referrer.id
    db.add(Referral(referrer_id=referrer.id, referred_id=user.id, reward_xp=reward_xp, rewarded=True))
    balance = lock_balance(db, referrer.id)
    balance.available_xp += reward_xp
    balance.total_xp += reward_xp
    balance.lifetime_earned += reward_xp
    from .models import RewardTransaction

    db.add(
        RewardTransaction(
            user_id=referrer.id,
            type="referral",
            amount=reward_xp,
            reason=f"Referral reward for user {user.telegram_id}",
            ref_id=str(user.telegram_id),
        )
    )
    return True


def get_current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    try:
        telegram_id = decode_access_token(authorization[7:])
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="user not found")
    user.last_active_at = _dt.datetime.now(_dt.timezone.utc)
    db.commit()
    return user


def require_not_banned(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    banned = db.query(BannedUser).filter_by(telegram_id=user.telegram_id).first()
    if banned:
        raise HTTPException(status_code=403, detail=f"account banned: {banned.reason or 'no reason given'}")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.telegram_id not in settings.admin_ids and not user.is_admin:
        raise HTTPException(status_code=403, detail="admin only")
    return user


def _as_aware(dt: _dt.datetime | None) -> _dt.datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=_dt.timezone.utc)
    return dt


def active_premium(db: Session, user_id: int) -> PremiumSubscription | None:
    now = _dt.datetime.now(_dt.timezone.utc)
    sub = (
        db.query(PremiumSubscription)
        .filter_by(user_id=user_id, active=True)
        .order_by(PremiumSubscription.expires_at.desc())
        .first()
    )
    if sub and _as_aware(sub.expires_at) is not None and _as_aware(sub.expires_at) <= now:
        sub.active = False
        db.commit()
        return None
    return sub


def user_public(user: User) -> dict:
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "photo_url": user.photo_url,
        "language_code": user.language_code,
        "is_admin": user.is_admin,
        "referral_code": user.referral_code,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def balance_public(balance: Balance | None) -> dict:
    if balance is None:
        return {"total_xp": 0, "available_xp": 0, "lifetime_earned": 0, "xp_spent": 0}
    return {
        "total_xp": balance.total_xp,
        "available_xp": balance.available_xp,
        "lifetime_earned": balance.lifetime_earned,
        "xp_spent": balance.xp_spent,
    }


def premium_public(db: Session, user_id: int) -> dict:
    sub = active_premium(db, user_id)
    if sub is None:
        return {"tier": "FREE", "expires_at": None, "badge": None}
    return {
        "tier": sub.tier,
        "expires_at": sub.expires_at.isoformat() if sub.expires_at else None,
        "badge": sub.tier,
    }
