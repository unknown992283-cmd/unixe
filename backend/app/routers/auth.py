"""Auth + profile + balance history routers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import (
    balance_public,
    get_current_user,
    get_or_create_balance,
    premium_public,
    upsert_user,
    user_public,
)
from ..models import RewardTransaction, User
from ..security import InitDataError, create_access_token, validate_init_data

router = APIRouter()


class VerifyRequest(BaseModel):
    initData: str = Field(..., min_length=1)


@router.post("/auth/verify")
def verify_auth(payload: VerifyRequest, db: Session = Depends(get_db)):
    try:
        tg_user = validate_init_data(payload.initData)
    except InitDataError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    # start_param arrives inside initData as `start_param` (e.g. ref_CODE).
    start_param = None
    from urllib.parse import parse_qsl

    start_param = dict(parse_qsl(payload.initData)).get("start_param")
    user = upsert_user(db, tg_user, start_param=start_param)
    token = create_access_token(user.telegram_id)
    return {"token": token, "user": user_public(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    balance = get_or_create_balance(db, user.id)
    return {
        "user": user_public(user),
        "balance": balance_public(balance),
        "premium": premium_public(db, user.id),
        "referral_code": user.referral_code,
    }


@router.get("/balance/history")
def balance_history(
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(RewardTransaction)
        .filter_by(user_id=user.id)
        .order_by(RewardTransaction.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "transactions": [
            {
                "id": r.id,
                "type": r.type,
                "amount": r.amount,
                "reason": r.reason,
                "ref_id": r.ref_id,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
