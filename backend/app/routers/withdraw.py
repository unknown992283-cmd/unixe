"""Withdrawal router (user side)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database import get_db, get_setting_int
from ..deps import lock_balance, require_not_banned
from ..models import RewardTransaction, User, WithdrawalRequest

router = APIRouter()

METHODS = {"bKash", "Nagad", "Bank transfer"}
FORBIDDEN_DETAIL_KEYS = {"pin", "otp", "password", "passcode", "secret"}
MAX_DETAIL_LEN = 128


class WithdrawDetails(BaseModel):
    model_config = ConfigDict(extra="allow")
    # Allow unknown keys so we can reject forbidden ones (pin/otp/...)
    # with a deliberate 400 instead of FastAPI's generic 422.

    account_number: str = Field(..., min_length=1, max_length=MAX_DETAIL_LEN)
    account_name: str | None = Field(default=None, max_length=MAX_DETAIL_LEN)
    bank_name: str | None = Field(default=None, max_length=MAX_DETAIL_LEN)
    branch: str | None = Field(default=None, max_length=MAX_DETAIL_LEN)


class WithdrawRequest(BaseModel):
    method: str
    amount: int = Field(..., gt=0)
    details: WithdrawDetails


@router.post("/withdraw")
def create_withdraw(payload: WithdrawRequest, user: User = Depends(require_not_banned), db: Session = Depends(get_db)):
    if payload.method not in METHODS:
        raise HTTPException(status_code=400, detail=f"method must be one of {sorted(METHODS)}")
    # Reject any pin/otp/password fields outright — never store credentials.
    extra_keys = {k.lower() for k in (payload.details.model_extra or {})}
    if extra_keys & FORBIDDEN_DETAIL_KEYS:
        raise HTTPException(status_code=400, detail="details must never contain pin, otp or password fields")
    min_xp = get_setting_int(db, "min_withdrawal_xp", 1000)
    if payload.amount < min_xp:
        raise HTTPException(status_code=400, detail=f"minimum withdrawal is {min_xp} XP")
    balance = lock_balance(db, user.id)
    if payload.amount > balance.available_xp:
        raise HTTPException(status_code=400, detail="insufficient available XP")
    balance.available_xp -= payload.amount
    req = WithdrawalRequest(
        user_id=user.id,
        method=payload.method,
        amount=payload.amount,
        details=payload.details.model_dump(exclude_none=True),
        status="PENDING",
    )
    db.add(req)
    db.add(
        RewardTransaction(
            user_id=user.id,
            type="withdrawal_reserve",
            amount=-payload.amount,
            reason=f"Withdrawal request via {payload.method}",
            ref_id=None,
        )
    )
    db.commit()
    db.refresh(req)
    return {
        "id": req.id,
        "method": req.method,
        "amount": req.amount,
        "status": req.status,
        "created_at": req.created_at.isoformat(),
    }


@router.get("/withdraw/history")
def withdraw_history(user: User = Depends(require_not_banned), db: Session = Depends(get_db)):
    rows = (
        db.query(WithdrawalRequest)
        .filter_by(user_id=user.id)
        .order_by(WithdrawalRequest.created_at.desc())
        .all()
    )
    return {
        "withdrawals": [
            {
                "id": r.id,
                "method": r.method,
                "amount": r.amount,
                "status": r.status,
                "payment_reference": r.payment_reference,
                "admin_note": r.admin_note,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }
