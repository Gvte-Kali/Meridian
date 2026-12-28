"""Run standalone with synthetic profiles only. No provider workers."""
from contextlib import closing
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory

if __name__ != "__main__":
    raise RuntimeError("Standalone test only")

root = TemporaryDirectory()
os.environ.update(MERIDIAN_DATA=root.name, MERIDIAN_HTTPS="0")
from portfolio import admin, users
from portfolio.app import app
from fastapi.testclient import TestClient

assert admin.DB.parent == Path(root.name)
manager = TestClient(app,base_url="http://localhost")
reader = TestClient(app,base_url="http://localhost")


def submit(client,action,url="/patrimoine",**form):
    csrf = re.search('name="csrf" value="([^"]+)',client.get("/patrimoine").text)[1]
    return client.post(url,data=dict(form,action=action,csrf=csrf))


with closing(admin.connect()) as db:
    setup = db.execute("SELECT value FROM config WHERE key='setup'").fetchone()[0]
password = secrets.token_urlsafe(24)
secret = secrets.token_urlsafe(24)
submit(manager,"login",username="admin",password=password,code=setup)
submit(manager,"rename",name="Privé A")
submit(manager,"account_mark",scope_profile="1",kind="Courant",currency="EUR",name="Secret",
       balance="98765",valued="2025-01-01",share="100")
submit(manager,"profile",name="Visible B")
submit(manager,"account_mark",scope_profile="2",kind="Joint",currency="EUR",name="Détail privé",
       balance="200",valued="2025-01-01",share="50",note="Caché")
result = submit(manager,"user_manage","/parametres?tab=users",operation="reader",
                current_password=password,target="viewer",new_password=secret,
                confirm_password=secret,reader_profile="2")
assert "Lecture · Visible B" in result.text
with closing(admin.connect()) as db:
    assert db.execute("SELECT access_profile FROM login_user WHERE username='viewer'").fetchone()[0]==2
    try:
        users.change(db,"disable","admin")
    except ValueError:
        pass
    else:
        raise AssertionError("Last admin was not protected")
login = submit(reader,"login",username="viewer",password=secret)
assert "Lecture seule" in login.text and "Visible B" in login.text and "100,00" in login.text
for path in ("/","/patrimoine?view=all","/patrimoine?tab=courant&book=1","/patrimoine?tab=budget"):
    response = reader.get(path)
    assert response.status_code==200 and "Visible B" in response.text
    for private in ("Privé A","98765","Détail privé","Caché","Secret","name=\"role\""):
        assert private not in response.text,private
for path in ("/parametres?tab=users","/parametres?tab=sheets","/activite","/simulateur","/revente"):
    assert reader.get(path).status_code==403,path
for action in ("history_allowed","weight","performance_mark","profile","switch","archive",
               "account_mark","bank_preview","sheets","user_manage","quote","plan_new","watch"):
    assert submit(reader,action,profile="1",scope_profile="2",allow="yes").status_code==403,action
assert "Lecture seule" in submit(reader,"theme_toggle").text
submit(manager,"archive")
assert "Lecture seule" not in reader.get("/").text
assert "Lecture seule" not in submit(reader,"login",username="viewer",password=secret).text
submit(manager,"restore",profile="2")
assert "Lecture seule" in submit(reader,"login",username="viewer",password=secret).text
submit(manager,"user_manage",operation="disable",target="viewer",current_password=password)
assert "Lecture seule" not in reader.get("/").text
manager.close()
reader.close()
root.cleanup()
print("Reader isolation and revocation OK")
