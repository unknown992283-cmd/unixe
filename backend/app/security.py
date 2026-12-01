"""Security: Telegram initData validation + JWT (HS256, 24h)."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

import jwt

from .config import settings

INITDATA_MAX_AGE_SECONDS = 86400  # 24h, per Telegram docs
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_SECONDS = 86400


class InitDataError(ValueError):
    pass


def validate_init_data(init_data: str) -> dict:
    """Validate Telegram WebApp initData per Telegram docs.

    Build data_check_string from sorted key=value pairs excluding `hash`,
    HMAC-SHA256 with key = SHA256(BOT_TOKEN) bytes, constant-time compare
    against the `hash` param. Reject auth_date older than 24h.
    Returns the parsed `user` JSON object.
    """
    if not init_data or not isinstance(init_data, str):
        raise InitDataError("initData is required")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise InitDataError("initData missing hash")
    if not settings.BOT_TOKEN:
        raise InitDataError("BOT_TOKEN is not configured on the server")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hashlib.sha256(settings.BOT_TOKEN.encode()).digest()
    computed = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed, received_hash):
        raise InitDataError("initData hash mismatch")

    auth_date = pairs.get("auth_date")
    if auth_date is not None:
        try:
            age = time.time() - int(auth_date)
        except ValueError:
            raise InitDataError("invalid auth_date")
        if age > INITDATA_MAX_AGE_SECONDS or age < -300:
            raise InitDataError("initData expired")

    user_raw = pairs.get("user")
    if not user_raw:
        raise InitDataError("initData missing user")
    try:
        user = json.loads(user_raw)
    except json.JSONDecodeError:
        raise InitDataError("initData user is not valid JSON")
    if not isinstance(user, dict) or "id" not in user:
        raise InitDataError("initData user missing id")
    return user


def create_access_token(telegram_id: int) -> str:
    now = int(time.time())
    payload = {"sub": str(telegram_id), "iat": now, "exp": now + JWT_EXPIRY_SECONDS}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> int:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise ValueError("token expired")
    except jwt.InvalidTokenError:
        raise ValueError("invalid token")
    sub = payload.get("sub")
    if sub is None:
        raise ValueError("invalid token payload")
    return int(sub)


def constant_time_compare(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)
