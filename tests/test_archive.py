import json
from pathlib import Path

import pytest

from engine.archive import SCHEMA, VERSION, decode, encode
from engine.bootstrap import prepare


def snapshot():
    return {
        "metadata": {"version": VERSION, "schema": SCHEMA, "group": "watchlist"},
        "tables": {"instrument": [json.dumps({"name":"Synthetic"})]},
        "settings": {},
    }


def test_encrypted_archive_and_rejected_tampering():
    document = snapshot()
    password = "fixture-password-long"
    first = encode(document,password)
    assert b"Synthetic" not in first
    assert first != encode(document,password)
    assert decode(first,password) == document
    with pytest.raises(ValueError,match="Mot de passe"):
        decode(first,"wrong-password-long")
    corrupted = first[:-1] + bytes([first[-1] ^ 1])
    with pytest.raises(ValueError,match="archive modifiée"):
        decode(corrupted,password)


@pytest.mark.parametrize("change", ["schema","tables","row","settings"])
def test_authenticated_but_unsupported_archives(change):
    document = snapshot()
    if change == "schema":
        document["metadata"]["schema"] = 9999
    elif change == "tables":
        document["tables"]["unexpected"] = []
    elif change == "row":
        document["tables"]["instrument"] = ["DROP TABLE prices"]
    else:
        document["settings"]["n8n_key"] = "private"
    with pytest.raises(ValueError):
        decode(encode(document,"fixture-password-long"),"fixture-password-long")


def test_bootstrap_new_and_existing(tmp_path):
    example = Path(__file__).resolve().parents[1] / ".env.example"
    (tmp_path / ".env.example").write_text(example.read_text())
    prepare(tmp_path,"desktop")
    config = tmp_path / ".env"
    value = config.read_text()
    assert "MERIDIAN_PROFILE=desktop" in value and "MERIDIAN_RESTART=no" in value
    assert "WEB_ENGINE_TOKEN=\n" not in value
    prepare(tmp_path,"server")
    assert config.read_text() == value
    config.write_text("POSTGRES_PASSWORD=legacy-synthetic\r\nENGINE_DB_PASSWORD=kept\r\n")
    prepare(tmp_path,"server")
    assert "POSTGRES_PASSWORD=legacy-synthetic\nENGINE_DB_PASSWORD=kept\n" in config.read_text()
    assert "MERIDIAN_MASTER_KEY=" in config.read_text()
