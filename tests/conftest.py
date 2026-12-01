"""Test fixtures: in-memory SQLite, TestClient, initData helpers."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("BOT_TOKEN", "123456:TESTTOKEN")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-that-is-long-enough-32+")
os.environ.setdefault("MONETAG_POSTBACK_SECRET", "test-postback-secret")
os.environ.setdefault("ADMIN_IDS", "111")
os.environ.setdefault("BOT_USERNAME", "unixe_test_bot")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from backend.app.database import get_db, seed_settings  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.models import Base, User  # noqa: E402

TEST_BOT_TOKEN = "123456:TESTTOKEN"
TEST_POSTBACK_SECRET = "test-postback-secret"


def build_init_data(user: dict | None = None, auth_date: int | None = None, tamper: bool = False) -> str:
    """Build a valid Telegram initData string (HMAC per Telegram docs)."""
    user = user or {"id": 1001, "first_name": "Test", "username": "tester", "language_code": "en"}
    auth_date = auth_date if auth_date is not None else int(time.time())
    pairs = {
        "user": json.dumps(user, separators=(",", ":")),
        "auth_date": str(auth_date),
    }
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hashlib.sha256(TEST_BOT_TOKEN.encode()).digest()
    digest = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    if tamper:
        digest = "0" * 64
    pairs["hash"] = digest
    return urlencode(pairs)


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Rate limiting is global/in-memory — reset between tests."""
    from backend.app.rate_limit import limiter

    limiter._buckets.clear()
    yield
    limiter._buckets.clear()


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = session_factory()
    seed_settings(db)
    db.close()
    yield engine, session_factory
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_engine):
    _, session_factory = db_engine

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def authed_client(client):
    """A TestClient + a registered user (telegram_id 1001) with a JWT."""
    r = client.post("/api/auth/verify", json={"initData": build_init_data()})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture()
def session_factory(db_engine):
    return db_engine[1]


def set_balance(session_factory, telegram_id: int, available: int, total: int | None = None, lifetime: int | None = None):
    from backend.app.models import Balance

    db = session_factory()
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    assert user is not None
    bal = db.query(Balance).filter_by(user_id=user.id).first()
    bal.available_xp = available
    bal.total_xp = total if total is not None else available
    bal.lifetime_earned = lifetime if lifetime is not None else available
    db.commit()
    db.close()


def make_admin_token(client, telegram_id: int = 111):
    r = client.post(
        "/api/auth/verify",
        json={"initData": build_init_data({"id": telegram_id, "first_name": "Admin", "username": "admin"})},
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]
