
from fastapi.testclient import TestClient
from jinja2 import nodes
import pytest

from web import app as web
from web.i18n import ENGLISH


@pytest.fixture
def client(monkeypatch):
    status = {"configured": False, "language": None}

    def engine(path, token="", data=None):
        if path == "status":
            return status.copy()
        if path == "setup":
            status.update(configured=True, language=data["language"])
            return {}
        if path == "language":
            assert token == "test-session"
            status["language"] = data["language"]
            return {}
        if path == "session":
            return {"valid": True}
        if path == "login":
            raise web.EngineError(401, "Identifiant, mot de passe ou code incorrect.")
        if path == "instrument?id=1":
            return {
                "id": 1, "name": "Cotação", "history": [["2026-01-01", 100], ["2026-01-02", 1234.5]],
                "analysis": {"rsi14": 56.75, "macd": {"value": 1234.5}, "price_returns": {"max": 0.125}},
                "models": {},
            }
        return {"instruments": [], "scores": {}, "activity": []}

    monkeypatch.setattr(web, "engine", engine)
    monkeypatch.setattr(web, "n8n_online", lambda: False)
    with TestClient(web.app) as client:
        yield client


def switch(client, language, destination="system"):
    return client.post("/language", data={
        "csrf": client.cookies.get(web.csrf_cookie),
        "language": language,
        "return_to": destination,
    }, follow_redirects=False)


@pytest.mark.parametrize(("language", "titles"), [
    ("en", ["Dashboard", "Watchlist", "Portfolios", "Trade Republic", "Comparison", "Providers",
            "Automation", "Reports", "System", "Backup", "Profitability calculator", "Financial profiles", "Instrument monitor", "Sources and events", "Alerts", "Demo", "Cotação"]),
    ("fr", ["Tableau de bord", "Watchlist", "Portefeuilles", "Trade Republic", "Comparateur", "Fournisseurs",
            "Automatisation", "Rapports", "Système", "Sauvegarde", "Calculateur de rentabilité", "Profils financiers", "Veille instruments", "Sources et événements", "Alertes", "Démonstration", "Cotação"]),
])
def test_all_authenticated_pages_use_selected_language(client, language, titles):
    setup = client.get("/setup")
    assert '<html lang="en">' in setup.text
    assert "First-time setup" in setup.text
    client.post("/setup", data={"csrf": client.cookies.get(web.csrf_cookie)})
    client.cookies.set(web.session_cookie, "test-session")
    if language == "fr":
        assert switch(client, language).status_code == 303
    for route, title in zip([*web.PAGES, "demo", "instrument?id=1"], titles, strict=True):
        response = client.get("/" + route)
        assert response.status_code == 200
        assert response.headers["Content-Language"] == language
        assert f'<html lang="{language}">' in response.text
        assert f"<h1>{title}</h1>" in response.text
    response = client.get("/instrument?id=1&tab=deep")
    assert ("1,234.50" if language == "en" else "1 234,50") in response.text
    assert ("+12.50%" if language == "en" else "+12,50 %") in response.text


def test_language_setting_csrf_validation_persistence_and_login_errors(client):
    assert client.post("/language", data={"language": "fr"}).status_code == 403
    client.get("/login")
    assert "Unsupported language." in switch(client, "xx").text
    response = switch(client, "fr", "restore")
    assert response.headers["location"] == "/restore"
    assert "Restaurer Meridian" in client.get("/restore").text
    assert "Français</option>" in client.get("/setup").text
    credentials = {"csrf": client.cookies.get(web.csrf_cookie), "username": "x", "password": "x"}
    assert "Identifiant, mot de passe ou code incorrect." in client.post("/login", data=credentials).text
    assert switch(client, "en", "//outside.example").headers["location"] == "/system"
    assert "Incorrect username, password, or code." in client.post("/login", data=credentials).text


def test_installation_language_outlives_browser_cookies(client):
    client.get("/setup")
    switch(client, "fr", "setup")
    client.post("/setup", data={"csrf": client.cookies.get(web.csrf_cookie)})
    with TestClient(web.app) as another_browser:
        login = another_browser.get("/login")
        assert 'lang="fr"' in login.text
        assert 'name="language"' not in login.text
        assert switch(another_browser, "en").headers["location"] == "/login"
        assert another_browser.get("/login").headers["Content-Language"] == "fr"
    client.cookies.set(web.session_cookie, "test-session")
    assert switch(client, "en").headers["location"] == "/system?saved=1"
    with TestClient(web.app, cookies={web.language_cookie: "fr"}) as another_browser:
        assert another_browser.get("/login").headers["Content-Language"] == "en"


def test_english_catalog_covers_explicit_template_messages():
    for path in (web.ROOT / "templates").glob("*.html"):
        tree = web.templates.env.parse(path.read_text(encoding="utf-8"))
        for call in tree.find_all(nodes.Call):
            if isinstance(call.node, nodes.Name) and call.node.name == "t" and isinstance(call.args[0], nodes.Const):
                assert call.args[0].value in ENGLISH, path.name
