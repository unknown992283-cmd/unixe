"""Admin routers — Bearer + ADMIN_IDS allowlist; every action is audited."""
from __future__ import annotations

import datetime as _dt

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import String, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import lock_balance, require_admin, user_public
from ..models import (
    AdminAuditLog,
    Balance,
    BannedUser,
    MonetagPostback,
    PremiumSubscription,
    RewardTransaction,
    SystemSetting,
    User,
    WithdrawalRequest,
)

router = APIRouter()


def _audit(db: Session, admin: User, action: str, target: str | None = None, details: dict | None = None):
    db.add(AdminAuditLog(admin_id=admin.telegram_id, action=action, target=target, details=details))


@router.get("/admin/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    now = _dt.datetime.now(_dt.timezone.utc)
    day_ago = now - _dt.timedelta(hours=24)
    total_users = db.query(func.count(User.id)).scalar() or 0
    active_24h = db.query(func.count(User.id)).filter(User.last_active_at >= day_ago).scalar() or 0
    total_xp_issued = db.query(func.coalesce(func.sum(Balance.lifetime_earned), 0)).scalar() or 0
    monetag_total = db.query(func.count(MonetagPostback.id)).scalar() or 0
    monetag_valued = db.query(func.count(MonetagPostback.id)).filter_by(reward_event_type="valued").scalar() or 0
    monetag_nonvalued = db.query(func.count(MonetagPostback.id)).filter_by(reward_event_type="non_valued").scalar() or 0
    premium_active = db.query(func.count(PremiumSubscription.id)).filter_by(active=True).scalar() or 0
    premium_by_tier = {
        row[0]: row[1]
        for row in db.query(PremiumSubscription.tier, func.count(PremiumSubscription.id))
        .filter_by(active=True)
        .group_by(PremiumSubscription.tier)
        .all()
    }
    pending = db.query(func.count(WithdrawalRequest.id)).filter_by(status="PENDING").scalar() or 0
    completed = db.query(func.count(WithdrawalRequest.id)).filter(WithdrawalRequest.status.in_(["APPROVED", "PAID"])).scalar() or 0
    return {
        "total_users": total_users,
        "active_users_24h": active_24h,
        "total_xp_issued": int(total_xp_issued),
        "monetag_events": {"total": monetag_total, "valued": monetag_valued, "non_valued": monetag_nonvalued},
        "premium_stats": {"active": premium_active, "by_tier": premium_by_tier},
        "pending_withdrawals": pending,
        "completed_withdrawals": completed,
    }


@router.get("/admin/users")
def list_users(
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(User).order_by(User.created_at.desc())
    if search:
        like = f"%{search}%"
        q = q.filter(
            (User.username.ilike(like)) | (User.first_name.ilike(like)) | (User.telegram_id.cast(String).ilike(like))
        )
    users = q.limit(limit).all()
    return {"users": [user_public(u) for u in users]}


@router.get("/admin/users/{telegram_id}")
def get_user(telegram_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    balance = db.query(Balance).filter_by(user_id=user.id).first()
    sub = db.query(PremiumSubscription).filter_by(user_id=user.id, active=True).first()
    banned = db.query(BannedUser).filter_by(telegram_id=telegram_id).first()
    return {
        "user": user_public(user),
        "balance": {"total_xp": balance.total_xp if balance else 0, "available_xp": balance.available_xp if balance else 0, "lifetime_earned": balance.lifetime_earned if balance else 0, "xp_spent": balance.xp_spent if balance else 0},
        "premium": {"tier": sub.tier if sub else "FREE", "expires_at": sub.expires_at.isoformat() if sub and sub.expires_at else None},
        "banned": {"banned": banned is not None, "reason": banned.reason if banned else None},
    }


@router.get("/admin/withdrawals")
def list_withdrawals(
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(WithdrawalRequest).order_by(WithdrawalRequest.created_at.desc())
    if status:
        q = q.filter_by(status=status.upper())
    rows = q.limit(limit).all()
    out = []
    for r in rows:
        user = db.query(User).filter_by(id=r.user_id).first()
        out.append({
            "id": r.id,
            "user_id": r.user_id,
            "telegram_id": user.telegram_id if user else None,
            "username": user.username if user else None,
            "method": r.method,
            "amount": r.amount,
            "details": r.details,
            "status": r.status,
            "payment_reference": r.payment_reference,
            "admin_note": r.admin_note,
            "created_at": r.created_at.isoformat(),
        })
    return {"withdrawals": out}


class ApproveRequest(BaseModel):
    payment_reference: str | None = None


def _get_withdrawal(db: Session, wid: int) -> WithdrawalRequest:
    row = db.query(WithdrawalRequest).filter_by(id=wid).first()
    if row is None:
        raise HTTPException(status_code=404, detail="withdrawal not found")
    return row


@router.post("/admin/withdrawals/{wid}/approve")
def approve_withdrawal(wid: int, payload: ApproveRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = _get_withdrawal(db, wid)
    if row.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"cannot approve a {row.status} withdrawal")
    row.status = "APPROVED"
    row.payment_reference = payload.payment_reference
    row.reviewed_by = admin.telegram_id
    _audit(db, admin, "withdrawal_approve", str(wid), {"payment_reference": payload.payment_reference})
    db.commit()
    return {"id": row.id, "status": row.status, "payment_reference": row.payment_reference}


@router.post("/admin/withdrawals/{wid}/mark-paid")
def mark_paid(wid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = _get_withdrawal(db, wid)
    if row.status != "APPROVED":
        raise HTTPException(status_code=400, detail=f"only an APPROVED withdrawal can be marked PAID (current: {row.status})")
    row.status = "PAID"
    row.reviewed_by = admin.telegram_id
    _audit(db, admin, "withdrawal_mark_paid", str(wid))
    db.commit()
    return {"id": row.id, "status": row.status}


class RejectRequest(BaseModel):
    reason: str | None = None


@router.post("/admin/withdrawals/{wid}/reject")
def reject_withdrawal(wid: int, payload: RejectRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = _get_withdrawal(db, wid)
    if row.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"cannot reject a {row.status} withdrawal")
    row.status = "REJECTED"
    row.admin_note = payload.reason
    row.reviewed_by = admin.telegram_id
    # Refund the reserved XP.
    balance = lock_balance(db, row.user_id)
    balance.available_xp += row.amount
    db.add(RewardTransaction(user_id=row.user_id, type="withdrawal_refund", amount=row.amount, reason=f"Withdrawal #{row.id} rejected", ref_id=str(row.id)))
    _audit(db, admin, "withdrawal_reject", str(wid), {"reason": payload.reason, "refunded_xp": row.amount})
    db.commit()
    return {"id": row.id, "status": row.status}


class BanRequest(BaseModel):
    reason: str | None = None


@router.post("/admin/users/{telegram_id}/ban")
def ban_user(telegram_id: int, payload: BanRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    if db.query(BannedUser).filter_by(telegram_id=telegram_id).first() is None:
        db.add(BannedUser(telegram_id=telegram_id, reason=payload.reason, banned_by=admin.telegram_id))
    _audit(db, admin, "user_ban", str(telegram_id), {"reason": payload.reason})
    db.commit()
    return {"telegram_id": telegram_id, "banned": True}


@router.post("/admin/users/{telegram_id}/unban")
def unban_user(telegram_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.query(BannedUser).filter_by(telegram_id=telegram_id).first()
    if row is not None:
        db.delete(row)
    _audit(db, admin, "user_unban", str(telegram_id))
    db.commit()
    return {"telegram_id": telegram_id, "banned": False}


@router.get("/admin/settings")
def list_settings(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    return {"settings": [{"key": r.key, "value": r.value, "description": r.description} for r in rows]}


class SettingUpdate(BaseModel):
    key: str
    value: str


@router.put("/admin/settings")
def update_setting(payload: SettingUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.query(SystemSetting).filter_by(key=payload.key).first()
    if row is None:
        raise HTTPException(status_code=404, detail="unknown setting key")
    row.value = payload.value
    _audit(db, admin, "setting_update", payload.key, {"value": payload.value})
    db.commit()
    return {"key": row.key, "value": row.value}


class AnnouncementRequest(BaseModel):
    message: str


@router.post("/admin/announcements")
def create_announcement(payload: AnnouncementRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Announcements are NOT a DB table: the announcement is recorded as an
    admin_audit_logs entry (action=announcement) and returned. The BOT
    delivers it — see bot/handlers/admin.py /announcement, which reads the
    audit log and broadcasts to all users. API-driven approvals should be
    followed by a bot broadcast (documented in DEPLOY.md)."""
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="message is empty")
    _audit(db, admin, "announcement", None, {"message": payload.message})
    db.commit()
    return {"ok": True, "message": payload.message, "note": "Recorded in audit log; the bot broadcasts it to all users."}


@router.get("/admin/audit-logs")
def audit_logs(
    limit: int = Query(100, ge=1, le=500),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(limit).all()
    return {
        "logs": [
            {"id": r.id, "admin_id": r.admin_id, "action": r.action, "target": r.target, "details": r.details, "created_at": r.created_at.isoformat()}
            for r in rows
        ]
    }
