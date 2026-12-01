"""Premium unlock tests."""
from __future__ import annotations

import datetime as _dt

from tests.conftest import set_balance


def test_unlock_deducts_xp(authed_client, session_factory):
    set_balance(session_factory, 1001, available=6000)
    r = authed_client.post("/api/premium/unlock", json={"tier": "PREMIUM"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tier"] == "PREMIUM"
    assert body["xp_cost"] == 5000
    assert body["expires_at"]
    me = authed_client.get("/api/me").json()
    assert me["balance"]["available_xp"] == 1000
    assert me["premium"]["tier"] == "PREMIUM"


def test_insufficient_xp_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=4000)
    r = authed_client.post("/api/premium/unlock", json={"tier": "PREMIUM"})
    assert r.status_code == 400
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 4000


def test_double_unlock_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=20000)
    assert authed_client.post("/api/premium/unlock", json={"tier": "PREMIUM"}).status_code == 200
    r = authed_client.post("/api/premium/unlock", json={"tier": "VIP"})
    assert r.status_code == 400


def test_expiry_set_from_duration(authed_client, session_factory):
    set_balance(session_factory, 1001, available=20000)
    before = _dt.datetime.now(_dt.timezone.utc)
    r = authed_client.post("/api/premium/unlock", json={"tier": "VIP"})
    assert r.status_code == 200, r.text
    expires = _dt.datetime.fromisoformat(r.json()["expires_at"])
    if expires.tzinfo is None:  # SQLite stores naive datetimes (UTC)
        expires = expires.replace(tzinfo=_dt.timezone.utc)
    delta = (expires - before).total_seconds()
    # VIP duration default is 30 days.
    assert 29 * 86400 < delta <= 30 * 86400 + 60


def test_invalid_tier_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=20000)
    r = authed_client.post("/api/premium/unlock", json={"tier": "GOLD"})
    assert r.status_code == 400


def test_plans_endpoint(authed_client):
    r = authed_client.get("/api/premium/plans")
    assert r.status_code == 200, r.text
    plans = {p["tier"]: p for p in r.json()["plans"]}
    assert plans["FREE"]["cost"] == 0
    assert plans["PREMIUM"]["cost"] == 5000
    assert plans["VIP"]["cost"] == 15000
    assert plans["FREE"]["active"] is True
