"""One-way export into a dedicated worksheet with a Google service account."""

import base64
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

TOKEN = "https://oauth2.googleapis.com/token"
BASE = "https://sheets.googleapis.com/v4/spreadsheets/"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, data, headers):
    with build_opener(NoRedirect()).open(
        Request(url, data=data, headers=headers), timeout=10
    ) as response:
        return json.loads(response.read(500000))


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def synchronize(key, sheet, rows):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    if key["type"] != "service_account" or not re.fullmatch(
        "[a-zA-Z0-9_-]{20,128}", sheet
    ):
        raise ValueError("Identifiants invalides.")
    from .exports import TABS

    tabs = rows if isinstance(rows, dict) else {"Positions": rows}
    if not tabs or not set(tabs) <= set(TABS):
        raise ValueError("Onglet protégé ou inconnu.")
    now = int(time.time())
    claims = {
        "iss": key["client_email"],
        "aud": TOKEN,
        "iat": now,
        "exp": now + 600,
        "scope": "https://www.googleapis.com/auth/spreadsheets",
    }
    message = (
        encode(b'{"alg":"RS256","typ":"JWT"}')
        + b"."
        + encode(json.dumps(claims).encode())
    )
    private = serialization.load_pem_private_key(key["private_key"].encode(), None)
    signature = private.sign(message, padding.PKCS1v15(), hashes.SHA256())
    auth = urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": message + b"." + encode(signature),
        }
    ).encode()
    token = request(TOKEN, auth, {})["access_token"]
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    url = BASE + sheet
    info = request(url + "?fields=sheets.properties", None, headers)
    ids = {s["properties"]["title"]: s["properties"]["sheetId"] for s in info["sheets"]}
    updates = []
    for title, lines in tabs.items():
        values = [
            {"values": [{"userEnteredValue": {"stringValue": str(v)}} for v in row]}
            for row in lines
        ]
        updates.append(
            {
                "updateCells": {
                    "range": {
                        "sheetId": ids[title],
                        "startColumnIndex": 0,
                        "endColumnIndex": 6,
                    },
                    "rows": values,
                    "fields": "userEnteredValue",
                }
            }
        )
    body = json.dumps({"requests": updates}).encode()
    if len(body) > 2_000_000:
        raise ValueError("Export trop volumineux.")
    request(url + ":batchUpdate", body, headers)
