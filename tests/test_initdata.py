"""initData validation tests."""
from __future__ import annotations

import time

from tests.conftest import build_init_data


def test_valid_initdata_accepted(client):
    r = client.post("/api/auth/verify", json={"initData": build_init_data()})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token"]
    assert body["user"]["telegram_id"] == 1001
    assert body["user"]["referral_code"]


def test_tampered_hash_rejected(client):
    r = client.post("/api/auth/verify", json={"initData": build_init_data(tamper=True)})
    assert r.status_code == 401


def test_expired_auth_date_rejected(client):
    old = int(time.time()) - 90000  # > 24h ago
    r = client.post("/api/auth/verify", json={"initData": build_init_data(auth_date=old)})
    assert r.status_code == 401


def test_missing_hash_rejected(client):
    from urllib.parse import urlencode

    init_data = urlencode({"user": '{"id": 1001}', "auth_date": str(int(time.time()))})
    r = client.post("/api/auth/verify", json={"initData": init_data})
    assert r.status_code == 401


def test_missing_initdata_rejected(client):
    r = client.post("/api/auth/verify", json={"initData": ""})
    assert r.status_code in (401, 422)


def test_me_requires_bearer(client):
    r = client.get("/api/me")
    assert r.status_code == 401


def test_me_returns_user_balance_premium(authed_client):
    r = authed_client.get("/api/me")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["balance"]["available_xp"] == 0
    assert body["premium"]["tier"] == "FREE"
    assert body["referral_code"]
