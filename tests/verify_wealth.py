"""Standalone synthetic ASGI and encrypted transfer smoke test, never use a real DB."""

import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

if __name__ != "__main__":
    raise RuntimeError("Run as a standalone script")

sandbox = tempfile.TemporaryDirectory()
os.environ["MERIDIAN_DATA"] = sandbox.name
os.environ["MERIDIAN_BACKUPS"] = sandbox.name
os.environ["MERIDIAN_HTTPS"] = "0"
from portfolio import admin

assert admin.DB.parent == Path(sandbox.name)
from fastapi.testclient import TestClient
from portfolio.app import app, connect
import re, secrets

c = TestClient(app, base_url="http://localhost")


def post(action, **data):
    url = "/patrimoine?tab=courant"
    token = re.search('name="csrf" value="([^"]+)', c.get(url).text)[1]
    return c.post(url, data=dict(data, csrf=token, action=action))


r = post(
    "login",
    username="testuser",
    password=os.environ["UX_PASSWORD"] if os.environ.get("M10_UI")=="1" else secrets.token_urlsafe(24),
    code=connect().execute("select value from config where key='setup'").fetchone()[0],
)
assert "Se déconnecter" in r.text, re.findall('role="alert".{0,80}', r.text)
for tab, title in [
    ("investments", "Voir les positions"),
    ("analysis", "Allocation"),
    ("courant", "Transactions et compte courant"),
    ("dashboard", "Comptes courants"),
    ("projection", "Projection"),
]:
    r = c.get("/patrimoine?tab=" + tab)
    assert r.status_code == 200 and title in r.text, tab
print("ASGI OK")
r = post(
    "account_mark",
    scope_profile="1",
    kind="Joint",
    currency="EUR",
    name="Test <em>",
    balance="120,50",
    valued="2024-01-01",
    share="50",
)
assert "60,25 €" in r.text and "120,50 €" in r.text and "Test &lt;em&gt;" in r.text
print("account OK")
url = "/patrimoine?tab=courant"
# The shared entry point must not commit during the preview.
upload_url = "/activite?tab=import"
r = c.get(upload_url)
assert r.text.count('type="file"') == 1
def statement(raw, **options):
    data = dict(action="statement_preview", scope_profile="1", csrf=re.search('name="csrf" value="([^"]+)', r.text)[1], account="1")
    data.update(options)
    return c.post(upload_url, data=data, files={"file": ("sample.csv", raw)})

sample = b"Date,Montant,Devise\n2025-01-01,-10.00,EUR"
assert "Profil modifié" in statement(sample, scope_profile="2").text
assert "Choisissez le compte" in statement(sample, account="").text
assert "XLSX illisible" in statement(b"PK\x03\x04").text
assert "Confirmer 1" in statement(sample).text
with closing(connect()) as db:
    assert not db.execute("SELECT 1 FROM bank_entry").fetchone()
    mapping = {("DEFAULT" if kind=="CTO" else kind): str(key)
               for key,kind in db.execute("SELECT id,kind FROM book WHERE owner=1")}
native = Path("tests/fixtures/trade_republic_fr.csv").read_bytes()
result = statement(native, **mapping)
assert "sample.csv" in result.text and "Aperçu" in result.text, re.findall('role="alert".{0,180}', result.text)
print("Shared import OK")


def hidden(key):
    return re.search('name="' + key + '" value="([^"]+)', r.text)[1]


r = c.post(
    url,
    data=dict(
        action="bank_preview", account="1", scope_profile="1", csrf=hidden("csrf")
    ),
    files=dict(statement=("x.csv", b"Date,Montant,Devise\n2025-01-01,-10.00,EUR")),
)
assert "Confirmer 1" in r.text
r = post("bank_confirm", account="1", scope_profile="1", review=hidden("review"))
assert "1 ajoutées" in r.text
with closing(sqlite3.connect(next(admin.ROOT.glob("import-*.sqlite")))) as saved:
    assert saved.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert saved.execute("SELECT COUNT(*) FROM bank_entry").fetchone()[0]==1
print("bank OK")
r = c.get("/patrimoine?tab=budget&view=monthly&month=2025-01")
assert "Résultats partiels" in r.text and "01/12/2024" in r.text and "31/12/2024" in r.text
assert c.post(url,data=dict(action="expense_new",csrf="invalid")).status_code==403
for params in ("view=expenses&month=invalid","view=journal&from=invalid","view=journal&q=%3Cscript%3E"):
    page=c.get("/patrimoine?tab=budget&"+params)
    assert page.status_code==200 and 'value="<script>"' not in page.text
print("budget OK")
r = c.get("/patrimoine?tab=notifications")
assert "Préférences personnelles" in r.text
r = post(
    "reminder_rule",
    scope_profile="1",
    item="0",
    zone="Europe/Paris",
    enabled="yes",
    delays="0,1,7",
    clock="09:00",
)
assert "checked" in c.get("/patrimoine?tab=notifications").text
print("reminders OK")
r = post("wealth_mark", scope_profile="1")
r = c.get("/patrimoine")
assert "Net connu" in r.text and "50 derniers" in r.text
print("wealth OK")
code = "FR0000000000"
from portfolio.ledger import valid_isin

code = next(code[:-1] + str(i) for i in range(10) if valid_isin(code[:-1] + str(i)))
post("instrument_add", isin=code, name="Synthétique", ticker="TEST")
r = c.get("/parametres?tab=registry")
assert "Places de cotation documentées" in r.text
post("watch", isin=code, scope_profile="1", follow="yes")
r = c.get("/patrimoine?tab=investments")
assert code in r.text
print("catalog OK")
post(
    "holding",
    book="1",
    isin=code,
    name="Synthétique",
    units="2.5",
    average="10",
    price="12",
)
post("movement", book="1", isin=code, side="vente", quantity="1", amount="12", fees="1")
r = c.get("/patrimoine?tab=dashboard&book=1")
assert "Rendement latent" in r.text and "Historique des opérations · 1" in r.text
print("position OK")
post(
    "saving_create",
    scope_profile="1",
    kind="Programmé",
    frequency="Mensuel",
    book="1",
    isin=code,
    amount="10",
    enabled="yes",
    starts="2025-01-31",
)
r = c.get("/patrimoine?tab=projection")
assert "Reste prévu ce mois" in r.text
print("plan OK")
assert (
    c.post(url, data=dict(action="bank_void", batch=1, agree="yes")).status_code == 403
)
post(
    "plan_new",
    scope_profile="1",
    period="2025-01",
    starts="2025-01-01",
    account="1",
    kind="Dépense",
    name="Fictif",
    note="",
    category="",
    due="31",
    amount="10",
    enabled="yes",
)
post(
    "budget_limit",
    scope_profile="1",
    period="2025-01",
    currency="EUR",
    category="Dépense fixe",
    amount="50",
)
for stamp, nav, flow in [("2023-01-01", "100", "0"), ("2024-01-01", "160", "50")]:
    post("performance_mark", scope_profile="1", book="1", day=stamp, nav=nav, flow=flow)
assert "TWR net 10.00 %" in c.get("/patrimoine?tab=analysis").text
post(
    "goal_create",
    scope_profile="1",
    name="Objectif test",
    target="100",
    monthly="10",
    source=["a1", "a1", "b1"],
)
# Joint ownership applies after the imported debit: (120.50 - 10) / 2 + 18.
assert "73.25 %" in c.get("/patrimoine?tab=projection").text
post("account_mark",scope_profile="1",account="1",name="Test <em>",balance="120,50",valued="2025-01-02",share="50")
assert "78.25 %" in c.get("/patrimoine?tab=projection").text
post("weight", scope_profile="1", isin=code, weight="100")
assert "Allocation cible · 100 / 100" in c.get("/patrimoine?tab=analysis").text
analysis_url = "/patrimoine?tab=analysis"
r = c.get(analysis_url)
r = c.post(
    analysis_url,
    data=dict(
        csrf=hidden("csrf"),
        action="rebalance",
        scope_profile="1",
        fee="1",
        contribution="25",
        fraction=code,
    ),
)
assert "Aucune position modifiée" in r.text and "liquidités restantes 0,00" in r.text
assert connect().execute("SELECT units FROM holding").fetchone()[0] == "1.5"
from portfolio import market

with closing(connect()) as db, db:
    for i in range(1, 22):
        market.record(
            db,
            code,
            "Synthétique",
            "TEST",
            "XPAR",
            "Brut",
            f"2024-01-{i:02}",
            dict(close=i),
            "2024-02-01",
        )
r = c.get("/patrimoine?tab=investments&isin=" + code)
assert "21 observations" in r.text and "RSI 14" in r.text and "<polyline" in r.text
from portfolio import exports

r = c.get("/parametres?tab=sheets")
assert "Autoriser les transactions" in r.text
with closing(connect()) as db:
    payload = exports.build(db, 1, exports.TABS)
    assert set(payload) == set(exports.TABS)
    assert "Test <em>" not in str(payload)
    assert "Transactions" not in exports.build(db, 1, ["Positions"])
with patch("portfolio.app.synchronize") as mock:
    form_data = dict(
        action="sheets",
        csrf=hidden("csrf"),
        scope_profile="1",
        tabs=["Positions", "Budget"],
        consent="yes",
        scheduled="yes",
        spreadsheet="synthetic-sheet-identifier",
    )
    r = c.post(
        "/parametres?tab=sheets", data=form_data, files=dict(key=("key.json", b"{}"))
    )
    assert mock.call_count == 1 and "Planificateur externe autorisé" in r.text
with patch("portfolio.sheets.synchronize") as mock:
    exports.scheduled(1, 1, {})
    assert set(mock.call_args.args[2]) == {"Positions", "Budget"}
    post("sheets_stop", scope_profile="1")
    try:
        exports.scheduled(1, 1, {})
    except ValueError:
        pass
    else:
        raise AssertionError("Revocation")
print("Scheduled mock OK")

from html import unescape

r = c.get("/patrimoine?tab=investments&isin=" + code + "&topic=Valorisation")
request_text = unescape(
    re.search(r"<textarea id=.research-prompt.[^>]*>(.*?)</textarea>", r.text, re.S)[1]
)
assert (
    code in request_text and "Budget" in request_text and "Valorisation" in request_text
)
assert (
    "synthetic-sheet-identifier" not in request_text and "Test <em>" not in request_text
)
r = c.get("/simulateur")
r = c.post(
    "/simulateur",
    data=dict(
        csrf=hidden("csrf"),
        action="compare_scenarios",
        years="1",
        inflation="10",
        initial_1="110",
        monthly_1="0",
        scenario_a="-10",
        scenario_b="0",
        scenario_c="10",
    ),
)
assert "121,00" in r.text and "99,00" in r.text
underlying = next("FR000000001"+str(i) for i in range(10) if valid_isin("FR000000001"+str(i)))
post("instrument_fact",isin=code,scope_profile="1",asset="ETF",pea="Inconnu",checked="",evidence="",sector="",country="",benchmark="")
post("composition",isin=code,scope_profile="1",asof="2025-01-01",source="Test ETF",components=underlying+";57,8;France;Test;EUR")
assert "part inconnue 42.2 %" in c.get("/patrimoine?tab=investments&isin="+code).text
assert "Test ETF" in c.get("/patrimoine?tab=analysis").text

post("fundamentals",scope_profile="1",isin=code,asset="ETF",currency="EUR",
     asof="2025-01-10",period_end="2024-12-31",source="Notice fictive",ter="0,18",policy="Capitalisation")
detail=c.get("/patrimoine?tab=investments&isin="+code)
assert "Frais annuels TER (%)" in detail.text and "0.18" in detail.text and "Notice fictive" in detail.text
assert "Ajouter les données publiées" in c.get("/parametres?tab=registry").text
post("wealth_mark",scope_profile="1")
r=c.get("/patrimoine")
assert "Évolution du net connu" in r.text and "Résultat hors flux" in r.text
book_url="/patrimoine?tab=dashboard&book=1"
assert "Division ou regroupement" in c.get(book_url).text
split=dict(scope_profile="1",book="1",isin=code,new="2",old="1",expected="1.5",
           effective="2025-01-01",evidence="Test fictif",confirm="yes")
post("previous_close",book="1",isin=code,close_price="22",close_session="2024-12-31")
post("split",**split)
post("split",**split)
assert "Valorisation suspendue" in c.get(book_url).text
post("quote",book="1",isin=code,price="6")
assert "Valorisation suspendue" not in c.get(book_url).text
with closing(connect()) as db:
    from portfolio.ledger import positions
    assert positions(db,1)[1,code]["value"]==18
post("whole",book="1",isin=code,scope_profile="1",whole="yes")
post("movement",book="1",isin=code,side="achat",quantity="0.5",amount="10",fees="1")
post("movement",book="1",isin=code,side="achat",quantity="1",amount="10",fees="1",
     currency="USD",fx="0.9",effective="2025-01-01",evidence="Fictif")
with closing(connect()) as db:
    from decimal import Decimal
    units,cost=db.execute("SELECT units,cost FROM holding WHERE book=1").fetchone()
    assert Decimal(units)==4 and Decimal(cost)==25,(units,cost)
assert "Conversions en euros" in c.get(book_url).text

tables = (
    "share_split","whole_security","conversion_note",
    "issuer_record",
    "fund_report", "constituent",
    "market_bar",
    "target_weight",
    "wealth_goal",
    "goal_source",
    "performance_mark",
    "manual_account",
    "manual_mark",
    "bank_entry",
    "bank_batch",
    "budget_limit",
    "recurring",
    "recurrence_version",
    "reminder_rule",
    "watch_item",
    "saving_plan",
    "plan_change",
    "wealth_mark",
    "holding",
    "movement",
)


def snapshot():
    with closing(admin.connect()) as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        return {
            name: [
                tuple(row) for row in db.execute(f"SELECT * FROM {name} ORDER BY rowid")
            ]
            for name in tables
        }


if os.name == "posix":
    assert admin.DB.stat().st_mode & 0o777 == 0o600
assert c.post(url, content=b"x" * (4 * 1024 * 1024 + 1)).status_code == 413
assert c.get(url, headers={"host": "untrusted.invalid"}).status_code == 400
assert "frame-ancestors" in c.get(url).headers["content-security-policy"]
assert c.get(url).headers["cache-control"] == "no-store"
assert (
    "Se déconnecter" not in TestClient(app, base_url="http://localhost").get(url).text
)
if os.environ.get("M10_UI")=="1":
    from datetime import date
    import uvicorn
    first=date.today().isoformat()[:7]+"-01"
    post("account_mark",scope_profile="1",account="1",name="Compte partagé",balance="120,50",valued="2025-01-02",share="50")
    for name,kind,amount,day in [("Salaire démo","Salaire","1800","2"),("Courses","Dépense","200","15"),("Placement","Plan d’épargne","120","19")]:
        post("plan_new",scope_profile="1",period=first[:7],starts=first,account="1",kind=kind,name=name,note="",category="Test",due=day,amount=amount,enabled="yes",variable="yes" if name=="Courses" else "")
    post("expense_category_save",scope_profile="1",name="Alimentation test")
    uvicorn.run(app,host="127.0.0.1",port=8108,access_log=False)
before = snapshot()
assert all(before.values())
with patch("getpass.getpass", return_value=secrets.token_urlsafe(24)):
    admin.archive("backup")
    admin.DB = Path(sandbox.name) / "restored.sqlite"
    admin.archive("restore")
    admin.initialize()
assert before == snapshot()
if os.name == "posix":
    assert admin.DB.stat().st_mode & 0o777 == 0o600
    assert (admin.ROOT / "transfer.bin").stat().st_mode & 0o777 == 0o600
print("Encrypted round trip OK")
c.close()
sandbox.cleanup()
