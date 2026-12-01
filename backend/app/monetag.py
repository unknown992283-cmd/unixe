"""Monetag server-to-server postback processing — the heart of UNIXE.

Verified against docs.monetag.com (do NOT invent params/auth):
  GET /api/monetag/postback?secret=...&ymid={ymid}&event_type={event_type}
      &reward_event_type={reward_event_type}&zone_id={zone_id}
      &sub_zone_id={sub_zone_id}&request_var={request_var}
      &telegram_id={telegram_id}&estimated_price={estimated_price}

Rules:
- Auth: `secret` query param YOU put in the URL stored in Monetag zone
  settings. Reject missing/wrong secret with 403 (constant-time compare).
- ONE reward per ymid: impression and click of one show share the ymid,
  and Monetag retries repeat it. Idempotency key = f"{ymid}:{event_type}".
- Reward ONLY `valued` events. `non_valued` = no payout = no XP.
  Click events must NOT grant a second reward.
- Monetag retries non-2xx for ~38h, so return 2xx for duplicates and for
  valid processed events; 403 only for bad secret; 400 for malformed.
- Never trust frontend callbacks — only this postback credits XP.
"""
from __future__ import annotations

import datetime as _dt
import logging
from decimal import Decimal, InvalidOperation

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import settings
from .database import get_setting_int
from .models import AdSession, Balance, MonetagPostback, RewardTransaction
from .security import constant_time_compare

log = logging.getLogger("unixe.monetag")

VALID_EVENT_TYPES = {"impression", "click"}
VALID_REWARD_TYPES = {"valued", "non_valued"}


def _today_start_utc() -> _dt.datetime:
    now = _dt.datetime.now(_dt.timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def credited_today_count(db: Session, user_id: int) -> int:
    """Number of ad sessions credited for this user today (UTC)."""
    return (
        db.query(func.count(AdSession.id))
        .filter(
            AdSession.user_id == user_id,
            AdSession.status == "credited",
            AdSession.created_at >= _today_start_utc(),
        )
        .scalar()
        or 0
    )


def process_postback(db: Session, params: dict[str, str]) -> tuple[int, dict]:
    """Process one Monetag postback. Returns (http_status, json_body)."""
    # 1. Secret check (constant-time). 403 only for a bad secret.
    secret = params.get("secret", "")
    expected = settings.MONETAG_POSTBACK_SECRET
    if not expected or not constant_time_compare(secret, expected):
        return 403, {"ok": False, "error": "invalid secret"}

    # 2. Validate required params.
    ymid = (params.get("ymid") or "").strip()
    event_type = (params.get("event_type") or "").strip()
    reward_event_type = (params.get("reward_event_type") or "").strip()
    if not ymid or event_type not in VALID_EVENT_TYPES or reward_event_type not in VALID_REWARD_TYPES:
        return 400, {"ok": False, "error": "malformed postback: ymid/event_type/reward_event_type required"}

    telegram_id = None
    if params.get("telegram_id"):
        try:
            telegram_id = int(params["telegram_id"])
        except ValueError:
            return 400, {"ok": False, "error": "malformed telegram_id"}
    estimated_price = None
    if params.get("estimated_price"):
        try:
            estimated_price = Decimal(params["estimated_price"])
        except InvalidOperation:
            return 400, {"ok": False, "error": "malformed estimated_price"}

    event_key = f"{ymid}:{event_type}"

    # 3. Idempotency insert — on unique conflict this is a Monetag retry.
    postback = MonetagPostback(
        event_key=event_key,
        ymid=ymid,
        telegram_id=telegram_id,
        event_type=event_type,
        reward_event_type=reward_event_type,
        zone_id=params.get("zone_id"),
        sub_zone_id=params.get("sub_zone_id"),
        request_var=params.get("request_var"),
        estimated_price=estimated_price,
        raw_query=dict(params),
        processed=False,
    )
    db.add(postback)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        log.info("Duplicate Monetag postback %s — already processed, returning 200", event_key)
        return 200, {"ok": True, "credited": False, "duplicate": True}

    # 4. Look up the ad session by ymid.
    session = db.query(AdSession).filter_by(ymid=ymid).first()
    if session is None:
        # Unknown ymid: store the row, return 200 — retries are pointless.
        postback.processed = True
        db.commit()
        log.warning("Monetag postback for unknown ymid=%s (event %s)", ymid, event_type)
        return 200, {"ok": True, "credited": False, "unknown_ymid": True}

    # 5. Clicks never grant XP (impression of the same ymid already did / will).
    if event_type == "click":
        postback.processed = True
        db.commit()
        return 200, {"ok": True, "credited": False}

    # 6. non_valued = no payout = no XP.
    if reward_event_type != "valued":
        session.status = "non_valued"
        session.zone_id = params.get("zone_id") or session.zone_id
        session.sub_zone_id = params.get("sub_zone_id") or session.sub_zone_id
        session.request_var = params.get("request_var") or session.request_var
        postback.processed = True
        db.commit()
        return 200, {"ok": True, "credited": False}

    # 7. Valued impression — credit once, in ONE transaction.
    if session.status == "credited":
        postback.processed = True
        db.commit()
        return 200, {"ok": True, "credited": False, "already_credited": True}

    reward_xp = get_setting_int(db, "reward_xp_per_ad", 10)
    daily_limit = get_setting_int(db, "daily_earn_limit", 20)
    if credited_today_count(db, session.user_id) >= daily_limit:
        # Daily limit hit: mark valued but credit 0 XP. Still 200.
        session.status = "valued"
        session.xp_credited = 0
        postback.processed = True
        db.commit()
        log.info("Daily earn limit hit for user %s (ymid=%s)", session.user_id, ymid)
        return 200, {"ok": True, "credited": False, "daily_limit": True}

    balance = db.query(Balance).filter_by(user_id=session.user_id).first()
    if balance is None:
        balance = Balance(user_id=session.user_id)
        db.add(balance)
    balance.available_xp += reward_xp
    balance.total_xp += reward_xp
    balance.lifetime_earned += reward_xp
    session.status = "credited"
    session.xp_credited = reward_xp
    session.zone_id = params.get("zone_id") or session.zone_id
    session.sub_zone_id = params.get("sub_zone_id") or session.sub_zone_id
    session.request_var = params.get("request_var") or session.request_var
    db.add(
        RewardTransaction(
            user_id=session.user_id,
            type="ad_reward",
            amount=reward_xp,
            reason="Monetag valued ad view",
            ref_id=ymid,
        )
    )
    postback.processed = True
    db.commit()
    return 200, {"ok": True, "credited": True, "xp": reward_xp}
