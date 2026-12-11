from decimal import Decimal
import os

from fastapi.testclient import TestClient
import pytest

from engine.portfolio import ledger
from engine.web_auth import digest, password_hash
from engine.workspace import isin_valid, vault
from web import app as web


def test_isin_control_digit():
    assert isin_valid("US0378331005")
    assert not isin_valid("US0378331004")
    assert not isin_valid("US000")


def test_portfolio_cost_basis_with_fees_and_dividends():
    money = Decimal
    operations = [
        (1, "buy", money("2.5"), money("100"), money("2"), money("0.8")),
        (1, "sell", money("0.5"), money("120"), money("1"), money("0.9")),
        (1, "dividend", money("0"), money("7"), money("2"), money("0.9")),
    ]
    position = ledger(operations)[1]
    assert position["quantity"] == money("2.0")
    assert position["cost"] == money("161.28")
    assert position["realized"] == money("12.78")
    assert position["dividends"] == money("4.5")
    with pytest.raises(ValueError, match="dépasserait"):
        ledger(operations[1:])


def test_password_hash_and_vault(monkeypatch):
    from cryptography.fernet import Fernet, InvalidToken

    monkeypatch.setenv("MERIDIAN_MASTER_KEY", Fernet.generate_key().decode())
    value = b"synthetic-token"
    encrypted = vault().encrypt(value)
    assert value not in encrypted
    assert vault().decrypt(encrypted) == value
    with pytest.raises(InvalidToken):
        Fernet(Fernet.generate_key()).decrypt(encrypted)
    assert password_hash("synthetic password", bytes(16)) != password_hash("synthetic password", bytes([1]) * 16)
    assert len(digest("example")) == 64


def test_login_requires_csrf_before_engine_call(monkeypatch):
    calls = []

    def fake(path, token="", data=None):
        calls.append(path)
        return {"configured": True}

    monkeypatch.setattr(web, "engine", fake)
    with TestClient(web.app) as client:
        response = client.get("/login")
        assert "Content-Security-Policy" in response.headers
        assert "HttpOnly" in response.headers["Set-Cookie"]
        csrf = client.cookies.get(web.csrf_cookie)
        response = client.post("/login", data={"username": "admin", "password": "sample"})
        assert response.status_code == 403
        assert calls == ["status"] * 2
        response = client.post("/login", data={"csrf": csrf, "username": "admin", "password": "sample"},
                               headers={"Origin": "https://foreign.example"})
        assert response.status_code == 403
        assert calls == ["status"] * 3
        response = client.get("/watchlist", follow_redirects=False)
        assert response.status_code == 303


def test_watchlist_escapes_supplied_labels(monkeypatch):
    def fake(path, token="", data=None):
        if path == "session":
            return {"valid": True}
        return {"instruments": [{
            "id": 1, "ticker": "AAA", "name": "<script>alert(1)</script>",
            "venue": "XPAR", "currency": "EUR", "asset_type": "action", "active": True,
        }]}

    monkeypatch.setattr(web, "engine", fake)
    with TestClient(web.app, cookies={web.session_cookie: "sample"}) as client:
        response = client.get("/watchlist")
        assert response.status_code == 200
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
        assert "<script>alert(1)</script>" not in response.text
        assert os.environ.get("WEB_ENGINE_TOKEN", "test-token") not in response.text


def test_opening_holding_tracks_remaining_average_in_listing_currency():
    money = Decimal
    operations = [
        (1, "opening", money("10.25"), money("39.50"), money(0), money("0.90")),
        (1, "sell", money("5.125"), money(45), money(0), money("0.95")),
    ]
    position = ledger(operations)[1]
    assert position["quantity"] == money("5.125")
    assert position["local_cost"] / position["quantity"] == money("39.50")
    assert position["cost"] == money("182.19375")
