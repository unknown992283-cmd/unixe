"""Shared DB helpers for the bot — direct SQLAlchemy access to the same
models the backend uses (backend/app/models.py is the single source of
truth)."""
from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

# Make `backend.app` importable: project root is two levels up from bot/.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.database import get_setting, get_setting_int, new_session, seed_settings  # noqa: E402
from backend.app.deps import get_or_create_balance, lock_balance, upsert_user  # noqa: E402
from backend.app.models import (  # noqa: E402
    AdminAuditLog,
    AdSession,
    Balance,
    BannedUser,
    MonetagPostback,
    PremiumSubscription,
    Referral,
    RewardTransaction,
    SystemSetting,
    User,
    WithdrawalRequest,
)

__all__ = [
    "PROJECT_ROOT",
    "settings",
    "get_setting",
    "get_setting_int",
    "new_session",
    "seed_settings",
    "get_or_create_balance",
    "lock_balance",
    "upsert_user",
    "AdminAuditLog",
    "AdSession",
    "Balance",
    "BannedUser",
    "MonetagPostback",
    "PremiumSubscription",
    "Referral",
    "RewardTransaction",
    "SystemSetting",
    "User",
    "WithdrawalRequest",
]


def tg_user_dict(tg_user) -> dict:
    return {
        "id": tg_user.id,
        "username": tg_user.username,
        "first_name": tg_user.first_name,
        "last_name": tg_user.last_name,
        "photo_url": None,
        "language_code": tg_user.language_code,
    }


def is_admin(telegram_id: int) -> bool:
    return telegram_id in settings.admin_ids


def now_utc() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)
