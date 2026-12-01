"""Monetag postback tests — the crediting rules."""
from __future__ import annotations

from tests.conftest import TEST_POSTBACK_SECRET, set_balance

BASE = "/api/monetag/postback"


def _postback(client, secret=TEST_POSTBACK_SECRET, **params):
    q = {"secret": secret, **params}
    return client.get(BASE, params=q)


def _valued_params(ymid, telegram_id=1001):
    return {
        "ymid": ymid,
        "event_type": "impression",
        "reward_event_type": "valued",
        "zone_id": "12395796",
        "telegram_id": str(telegram_id),
        "estimated_price": "0.0012000",
    }


def _make_session(authed_client):
    r = authed_client.post("/api/ads/session", json={"placement": "rewarded"})
    assert r.status_code == 200, r.text
    return r.json()["ymid"]


def test_valued_impression_credits_xp_once(authed_client, session_factory):
    ymid = _make_session(authed_client)
    r = _postback(authed_client, **_valued_params(ymid))
    assert r.status_code == 200, r.text
    assert r.json()["credited"] is True
    assert r.json()["xp"] == 10
    me = authed_client.get("/api/me").json()
    assert me["balance"]["available_xp"] == 10
    assert me["balance"]["lifetime_earned"] == 10


def test_retry_same_ymid_event_does_not_double_credit(authed_client):
    ymid = _make_session(authed_client)
    params = _valued_params(ymid)
    assert _postback(authed_client, **params).json()["credited"] is True
    # Monetag retry: same ymid + event_type
    r = _postback(authed_client, **params)
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert r.json().get("duplicate") is True
    me = authed_client.get("/api/me").json()
    assert me["balance"]["available_xp"] == 10


def test_non_valued_credits_nothing(authed_client):
    ymid = _make_session(authed_client)
    params = {**_valued_params(ymid), "reward_event_type": "non_valued", "estimated_price": "0.0000000"}
    r = _postback(authed_client, **params)
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 0
    status = authed_client.get(f"/api/ads/status/{ymid}").json()
    assert status["status"] == "non_valued"


def test_click_credits_nothing_extra(authed_client):
    ymid = _make_session(authed_client)
    params = _valued_params(ymid)
    assert _postback(authed_client, **params).json()["credited"] is True
    # Click for the same show (same ymid) must not grant a second reward.
    r = _postback(authed_client, **{**params, "event_type": "click"})
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 10


def test_click_only_without_impression_credits_nothing(authed_client):
    ymid = _make_session(authed_client)
    r = _postback(authed_client, **{**_valued_params(ymid), "event_type": "click"})
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 0


def test_bad_secret_403(authed_client):
    ymid = _make_session(authed_client)
    r = _postback(authed_client, secret="wrong-secret", **_valued_params(ymid))
    assert r.status_code == 403
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 0


def test_missing_secret_403(authed_client):
    r = authed_client.get(BASE, params={"ymid": "x", "event_type": "impression", "reward_event_type": "valued"})
    assert r.status_code == 403


def test_unknown_ymid_200_without_credit(authed_client):
    r = _postback(authed_client, **_valued_params("u9999-1234567890-abcdef12"))
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 0


def test_malformed_postback_400(authed_client):
    r = _postback(authed_client, event_type="impression", reward_event_type="valued")  # no ymid
    assert r.status_code == 400
    r = _postback(authed_client, ymid="u1-2-abcdef12", event_type="bogus", reward_event_type="valued")
    assert r.status_code == 400


def test_daily_limit_respected(authed_client, session_factory):
    from backend.app.models import SystemSetting

    db = session_factory()
    row = db.query(SystemSetting).filter_by(key="daily_earn_limit").first()
    row.value = "1"
    db.commit()
    db.close()

    ymid1 = _make_session(authed_client)
    assert _postback(authed_client, **_valued_params(ymid1)).json()["credited"] is True
    # Second ad today: session creation itself is blocked by the limit.
    r = authed_client.post("/api/ads/session", json={})
    assert r.status_code == 429
    # And a valued postback for an already-created session must not credit
    # past the limit either (simulate a session made before the limit hit).
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 10


def test_daily_limit_postback_no_credit_when_limit_hit(authed_client, session_factory):
    from backend.app.models import SystemSetting

    # Create two sessions first, then lower the limit to 1 and credit both.
    ymid1 = _make_session(authed_client)
    ymid2 = _make_session(authed_client)
    db = session_factory()
    row = db.query(SystemSetting).filter_by(key="daily_earn_limit").first()
    row.value = "1"
    db.commit()
    db.close()
    assert _postback(authed_client, **_valued_params(ymid1)).json()["credited"] is True
    r = _postback(authed_client, **_valued_params(ymid2))
    assert r.status_code == 200
    assert r.json()["credited"] is False
    assert r.json().get("daily_limit") is True
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 10
