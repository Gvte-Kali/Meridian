import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from portfolio import admin


class Migration(unittest.TestCase):
    def test_backup_before_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.multiple(admin, ROOT=root, DB=root / "portfolio.sqlite"):
                with closing(admin.connect()) as db, db:
                    db.executescript(admin.SCHEMA)
                    db.execute("INSERT INTO config VALUES ('signing','synthetic')")
                    db.execute("INSERT INTO profile(name) VALUES ('Recette')")
                with patch.object(admin, "before_migration", side_effect=OSError):
                    with self.assertRaises(OSError):
                        admin.initialize()
                self.assertEqual(admin.initialize(), "synthetic")
                admin.initialize()
                snapshot, = root.glob("before-v3-*.sqlite")
                with closing(sqlite3.connect(snapshot)) as copy:
                    self.assertEqual(copy.execute("PRAGMA user_version").fetchone()[0], 1)
                with closing(admin.connect()) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
                    self.assertEqual(db.execute("SELECT count(*) FROM profile").fetchone()[0],2)
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
