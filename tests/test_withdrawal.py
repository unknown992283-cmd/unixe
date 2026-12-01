"""Withdrawal flow tests."""
from __future__ import annotations

from tests.conftest import make_admin_token, set_balance

DETAILS = {"account_number": "01712345678", "account_name": "Test User"}


def _withdraw(client, amount, details=None, method="bKash"):
    return client.post("/api/withdraw", json={"method": method, "amount": amount, "details": details or DETAILS})


def test_insufficient_balance_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=500)
    r = _withdraw(authed_client, 1000)
    assert r.status_code == 400


def test_below_minimum_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=5000)
    r = _withdraw(authed_client, 500)  # min is 1000
    assert r.status_code == 400


def test_valid_request_reserves_balance(authed_client, session_factory):
    set_balance(session_factory, 1001, available=5000)
    r = _withdraw(authed_client, 1000)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "PENDING"
    me = authed_client.get("/api/me").json()
    assert me["balance"]["available_xp"] == 4000
    hist = authed_client.get("/api/balance/history").json()["transactions"]
    assert any(t["type"] == "withdrawal_reserve" and t["amount"] == -1000 for t in hist)


def test_approve_flow_keeps_reservation(authed_client, session_factory, client):
    set_balance(session_factory, 1001, available=5000)
    wid = _withdraw(authed_client, 1000).json()["id"]
    admin_token = make_admin_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    r = client.post(f"/api/admin/withdrawals/{wid}/approve", json={"payment_reference": "TRX123"}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "APPROVED"
    # Reservation stays: available XP does NOT come back on approve.
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 4000
    r = client.post(f"/api/admin/withdrawals/{wid}/mark-paid", headers=headers)
    assert r.status_code == 200
    assert r.json()["status"] == "PAID"


def test_reject_refunds(authed_client, session_factory, client):
    set_balance(session_factory, 1001, available=5000)
    wid = _withdraw(authed_client, 1000).json()["id"]
    admin_token = make_admin_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    r = client.post(f"/api/admin/withdrawals/{wid}/reject", json={"reason": "wrong number"}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "REJECTED"
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 5000
    hist = authed_client.get("/api/balance/history").json()["transactions"]
    assert any(t["type"] == "withdrawal_refund" and t["amount"] == 1000 for t in hist)


def test_double_approve_400(authed_client, session_factory, client):
    set_balance(session_factory, 1001, available=5000)
    wid = _withdraw(authed_client, 1000).json()["id"]
    admin_token = make_admin_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    assert client.post(f"/api/admin/withdrawals/{wid}/approve", json={}, headers=headers).status_code == 200
    r = client.post(f"/api/admin/withdrawals/{wid}/approve", json={}, headers=headers)
    assert r.status_code == 400


def test_pin_otp_field_rejected_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=5000)
    r = _withdraw(authed_client, 1000, details={**DETAILS, "pin": "1234"})
    assert r.status_code == 400
    r = _withdraw(authed_client, 1000, details={**DETAILS, "otp": "999999"})
    assert r.status_code == 400
    r = _withdraw(authed_client, 1000, details={**DETAILS, "password": "secret"})
    assert r.status_code == 400
    # Balance untouched
    assert authed_client.get("/api/me").json()["balance"]["available_xp"] == 5000


def test_invalid_method_400(authed_client, session_factory):
    set_balance(session_factory, 1001, available=5000)
    r = _withdraw(authed_client, 1000, method="PayPal")
    assert r.status_code == 400


def test_non_admin_cannot_approve(authed_client, session_factory):
    set_balance(session_factory, 1001, available=5000)
    wid = _withdraw(authed_client, 1000).json()["id"]
    r = authed_client.post(f"/api/admin/withdrawals/{wid}/approve", json={})
    assert r.status_code == 403
