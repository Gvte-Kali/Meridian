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
                snapshot, = root.glob("before-v4-*.sqlite")
                with closing(sqlite3.connect(snapshot)) as copy:
                    self.assertEqual(copy.execute("PRAGMA user_version").fetchone()[0], 1)
                with closing(admin.connect()) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
                    self.assertEqual(db.execute("SELECT count(*) FROM profile").fetchone()[0],2)
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

    def test_v3_admin_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.multiple(admin, ROOT=root, DB=root / "portfolio.sqlite"):
                admin.initialize()
                with closing(admin.connect()) as db, db:
                    db.execute("ALTER TABLE login_user DROP COLUMN access_profile")
                    db.execute("PRAGMA user_version=3")
                    db.execute("""INSERT INTO login_user(username,salt,password,revision,created)
                        VALUES ('legacy','synthetic','test','r','2025-01-01')""")
                admin.initialize()
                admin.initialize()
                old, = root.glob("before-v4-*.sqlite")
                with closing(sqlite3.connect(old)) as copy:
                    self.assertEqual(copy.execute("PRAGMA user_version").fetchone()[0],3)
                with closing(admin.connect()) as db:
                    row = db.execute("SELECT * FROM login_user WHERE username='legacy'").fetchone()
                    self.assertIsNone(row["access_profile"])
                    self.assertEqual(row["password"],"test")
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],4)
