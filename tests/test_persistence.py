import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from portfolio import persistence


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE login_user(id INTEGER PRIMARY KEY);
            INSERT INTO login_user VALUES(1),(2);
            CREATE TABLE book(id INTEGER PRIMARY KEY, owner INTEGER, kind TEXT);
            INSERT INTO book(owner,kind) VALUES(1,'CTO'),(1,'PEA');
        """)

    def test_limit_with_and_without_existing_duplicates(self):
        for legacy in (False, True):
            if legacy:
                self.db.execute("DROP INDEX one_broker_book")
                self.db.execute("INSERT INTO book(owner,kind) VALUES(1,'CTO')")
            persistence.migrate(self.db)
            persistence.migrate(self.db)
            for kind in ("CTO", "PEA"):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.db.execute("INSERT INTO book(owner,kind) VALUES(1,?)", (kind,))
                self.db.execute("INSERT INTO book(owner,kind) VALUES(?,?)", (2+legacy,kind))
            self.assertEqual(self.db.execute("SELECT COUNT(*) FROM book WHERE owner=1").fetchone()[0], 2+legacy)

    def test_settings_isolated_and_allowlisted(self):
        persistence.migrate(self.db)
        persistence.remember(self.db, 1, 2, dict(action="simulate_free", envelope="CTO",
                                                   goal="10", csrf="secret", password="secret"))
        self.assertEqual(persistence.get(self.db, 1, "free:2:CTO"), {"goal":"10"})
        self.assertIsNone(persistence.get(self.db, 2, "free:2:CTO"))
        self.assertIsNone(persistence.get(self.db, 1, "free:1:CTO"))
        self.db.execute("DELETE FROM login_user WHERE id=1")
        self.assertIsNone(persistence.get(self.db, 1, "free:2:CTO"))

    def test_backup_retention_and_failure(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(persistence, "BACKUPS", Path(folder)):
            other = Path(folder, "manual.sqlite")
            other.touch()
            for n in range(3):
                self.db.execute("INSERT INTO book(owner,kind) VALUES(1,'AV')")
                with self.assertRaises(RuntimeError):
                    persistence.snapshot(self.db)
                self.db.commit()
                persistence.snapshot(self.db)
            copies = sorted(Path(folder).glob("import-*.sqlite"))
            self.assertEqual(len(copies), 2)
            for count, path in zip((4,5),copies):
                with closing(sqlite3.connect(path)) as copy:
                    self.assertEqual(copy.execute("SELECT COUNT(*) FROM book").fetchone()[0],count)
                    self.assertEqual(copy.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
                persistence.snapshot(self.db)
            self.assertEqual(sorted(Path(folder).glob("import-*.sqlite")),copies)
            self.assertTrue(other.exists())
