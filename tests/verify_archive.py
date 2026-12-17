from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptography.exceptions import InvalidTag

from portfolio import admin

with TemporaryDirectory() as folder:
    admin.ROOT = Path(folder)
    admin.DB = admin.ROOT / "source.sqlite"
    first = admin.initialize()
    with closing(admin.connect()) as db, db:
        db.execute("INSERT INTO profile(name) VALUES ('Recette')")
    with patch("getpass.getpass", return_value="synthetic-test-transfer"):
        admin.archive("backup")
        try:
            admin.archive("restore")
        except FileExistsError:
            pass
        else:
            raise AssertionError("overwrite")
        admin.DB = admin.ROOT / "other.sqlite"
        admin.archive("restore")
        assert admin.initialize() != first
        with closing(admin.connect()) as db:
            assert db.execute("SELECT COUNT(*) FROM profile").fetchone()[0] == 2
        path = admin.ROOT / "transfer.bin"
        path.write_bytes(path.read_bytes()[:-1])
        try:
            admin.archive("restore")
        except InvalidTag:
            pass
        else:
            raise AssertionError("tamper")
print("encrypted transfer verified")
