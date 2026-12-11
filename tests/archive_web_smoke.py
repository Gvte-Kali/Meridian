"""Exercise the browser's archive forms against two isolated web processes."""
from http.cookiejar import CookieJar
import os
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request

SOURCE = "http://127.0.0.1:8000"
TARGET = "http://127.0.0.1:8001"
KEY = "synthetic-web-archive-test-password"
PASSWORD = os.environ["MERIDIAN_TEST_PASSWORD"]
SETUP = os.environ["MERIDIAN_TEST_SETUP"]


def client():
    jar = CookieJar()
    return build_opener(ProxyHandler({}), HTTPCookieProcessor(jar)), jar


def value(jar):
    return next(cookie.value for cookie in jar if cookie.name == "meridian_csrf")


def post(opener, base, path, data, kind="application/x-www-form-urlencoded"):
    if isinstance(data, dict):
        data = urlencode(data).encode()
    return opener.open(Request(base + path, data=data, headers={"Content-Type":kind,"Origin":base}), timeout=20)


def archive_submit(opener, jar, fields, blob):
    content = []
    boundary = b"fixture-boundary-acc163345"
    for key, value in {"csrf": csrf(jar), **fields}.items():
        content.extend([b"--" + boundary, f'Content-Disposition: form-data; name="{key}"'.encode(),
                        b"", value.encode()])
    content.extend([b"--" + boundary, b'Content-Disposition: form-data; name="file"; filename="synthetic.meridian"',
                    b"Content-Type: application/octet-stream", b"", blob, b"--" + boundary + b"--", b""])
    return post(opener,TARGET,"/restore",b"\r\n".join(content),
                "multipart/form-data; boundary=" + boundary.decode())


csrf = value
source, source_jar = client()
source.open(SOURCE + "/login",timeout=8).close()
post(source,SOURCE,"/login",{"csrf":csrf(source_jar),"username":"meridian-smoke","password":PASSWORD}).close()
source.open(SOURCE + "/backup",timeout=8).close()
with post(source,SOURCE,"/backup",{"csrf":csrf(source_jar),"password":KEY,"confirmation":KEY,"group":"meridian"}) as download:
    encrypted = download.read()
assert encrypted.startswith(b"MERIDIAN\x01")

target, target_jar = client()
target.open(TARGET + "/restore",timeout=8).close()
with archive_submit(target,target_jar,{"code":SETUP,"password":KEY,"intent":"preview"},encrypted) as preview:
    html = preview.read().decode()
assert "Verified contents" in html
import re
fingerprint = re.search(r'name="digest" value="([a-f0-9]{64})"',html)[1]
with archive_submit(target,target_jar,{"code":SETUP,"password":KEY,"intent":"apply",
                                     "confirmed":"yes","digest":fingerprint},encrypted) as restored:
    assert restored.geturl().endswith("/login")
with post(target,TARGET,"/login",{"csrf":csrf(target_jar),"username":"meridian-smoke","password":PASSWORD}) as logged:
    assert logged.geturl().endswith("/dashboard")
with target.open(TARGET + "/trade-republic",timeout=8) as result:
    assert "Couverture de l’historique" in result.read().decode()
print("Deux applications Web : téléchargement chiffré, aperçu, restauration et connexion avec compte/Trade Republic récupérés.")
