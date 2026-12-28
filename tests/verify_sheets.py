"""Offline check of service account signing and the outbound worksheet payload."""

import json
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from portfolio import sheets

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
credentials = {
    "private_key": pem.decode(),
    "type": "service_account",
    "client_email": "test@example.invalid",
}
answers = [
    {"access_token": "fake-token"},
    {"sheets": [{"properties": {"title": "Positions", "sheetId": 2}}]},
    {},
]
with patch.object(sheets, "request", side_effect=answers) as send:
    sheets.synchronize(credentials, "synthetic-sheet-identifier", [["=1+1"]])
    assert send.call_count == 3
    body = send.call_args.args[1]
    assert b"PRIVATE KEY" not in body and b"fake-token" not in body
    update = json.loads(body)["requests"][0]["updateCells"]
    assert update["range"]["sheetId"] == 2
    assert update["rows"][0]["values"][0]["userEnteredValue"] == {"stringValue": "=1+1"}
print("Sheets payload verified offline")
with patch.object(
    sheets,
    "request",
    side_effect=[
        {"access_token": "fake-token"},
        {
            "sheets": [
                {"properties": {"title": t, "sheetId": i}}
                for i, t in enumerate(("Positions", "Analyses", "Budget"))
            ]
        },
        {},
    ],
) as send:
    sheets.synchronize(
        credentials,
        "synthetic-sheet-identifier",
        {"Positions": [["A"]], "Budget": [["B"]]},
    )
    assert [
        r["updateCells"]["range"]["sheetId"]
        for r in json.loads(send.call_args.args[1])["requests"]
    ] == [0, 2]
    try:
        sheets.synchronize(
            credentials, "synthetic-sheet-identifier", {"Analyses": [["A"]]}
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Analyses")
print("Sheets selection verified offline")
