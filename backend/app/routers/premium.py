"""Premium plans + unlock router."""
from __future__ import annotations

import datetime as _dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db, get_setting_int
from ..deps import active_premium, lock_balance, require_not_banned
from ..models import AdminAuditLog, PremiumSubscription, RewardTransaction, User

router = APIRouter()

TIER_BENEFITS = {
    "FREE": ["Watch ads to earn XP", "Daily rewards", "Referral bonuses"],
    "PREMIUM": ["2x XP per ad", "No daily earn limit", "Premium badge", "Priority withdrawals"],
    "VIP": ["3x XP per ad", "No daily earn limit", "VIP badge", "Priority withdrawals", "Exclusive rewards"],
}


@router.get("/premium/plans")
def plans(user: User = Depends(require_not_banned), db: Session = Depends(get_db)):
    premium_cost = get_setting_int(db, "premium_cost", 5000)
    vip_cost = get_setting_int(db, "vip_cost", 15000)
    premium_days = get_setting_int(db, "premium_duration_days", 30)
    vip_days = get_setting_int(db, "vip_duration_days", 30)
    current = active_premium(db, user.id)
    current_tier = current.tier if current else "FREE"
    return {
        "plans": [
            {"tier": "FREE", "cost": 0, "duration_days": None, "benefits": TIER_BENEFITS["FREE"], "active": current_tier == "FREE"},
            {"tier": "PREMIUM", "cost": premium_cost, "duration_days": premium_days, "benefits": TIER_BENEFITS["PREMIUM"], "active": current_tier == "PREMIUM"},
            {"tier": "VIP", "cost": vip_cost, "duration_days": vip_days, "benefits": TIER_BENEFITS["VIP"], "active": current_tier == "VIP"},
        ]
    }


class UnlockRequest(BaseModel):
    tier: str


@router.post("/premium/unlock")
def unlock(payload: UnlockRequest, user: User = Depends(require_not_banned), db: Session = Depends(get_db)):
    tier = payload.tier.upper()
    if tier not in ("PREMIUM", "VIP"):
        raise HTTPException(status_code=400, detail="tier must be PREMIUM or VIP")
    if active_premium(db, user.id) is not None:
        raise HTTPException(status_code=400, detail="a premium subscription is already active")
    if tier == "PREMIUM":
        cost = get_setting_int(db, "premium_cost", 5000)
        days = get_setting_int(db, "premium_duration_days", 30)
    else:
        cost = get_setting_int(db, "vip_cost", 15000)
        days = get_setting_int(db, "vip_duration_days", 30)

    balance = lock_balance(db, user.id)
    if balance.available_xp < cost:
        raise HTTPException(status_code=400, detail="insufficient XP")
    now = _dt.datetime.now(_dt.timezone.utc)
    balance.available_xp -= cost
    balance.xp_spent += cost
    sub = PremiumSubscription(
        user_id=user.id, tier=tier, xp_cost=cost,
        starts_at=now, expires_at=now + _dt.timedelta(days=days), active=True,
    )
    db.add(sub)
    db.add(RewardTransaction(user_id=user.id, type="premium_purchase", amount=-cost, reason=f"Unlocked {tier}", ref_id=tier))
    db.add(AdminAuditLog(admin_id=user.telegram_id, action="premium_unlock", target=tier, details={"xp_cost": cost}))
    db.commit()
    db.refresh(sub)
    return {
        "tier": sub.tier,
        "xp_cost": sub.xp_cost,
        "starts_at": sub.starts_at.isoformat(),
        "expires_at": sub.expires_at.isoformat() if sub.expires_at else None,
        "active": sub.active,
    }
