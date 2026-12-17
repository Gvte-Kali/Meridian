import sqlite3
import unittest
from . import users


class UserTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE config(key TEXT PRIMARY KEY,value TEXT)")
        self.db.execute("CREATE TABLE profile(id INTEGER PRIMARY KEY,name TEXT)")
        self.db.execute("INSERT INTO profile VALUES (1,'Personnel')")
        salt, hashed = users.password_fields("legacy-password")
        self.db.executemany("INSERT INTO config VALUES (?,?)", [("username","admin"),("salt",salt),("password",hashed)])
        users.migrate(self.db)
        users.migrate(self.db)

    def test_migration_and_last_admin(self):
        self.assertIsNotNone(users.verify(self.db,"admin","legacy-password"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM config").fetchone()[0],0)
        for action in ("disable","delete"):
            with self.assertRaises(ValueError):
                users.change(self.db,action,"admin")

    def test_lifecycle_and_sessions(self):
        users.change(self.db,"add","secours","second-password")
        row = users.verify(self.db,"secours","second-password")
        session = dict(auth=True,uid=row["id"],revision=row["revision"])
        self.assertIsNotNone(users.current(self.db,session))
        users.change(self.db,"disable","secours")
        self.assertIsNone(users.current(self.db,session))
        self.assertIsNone(users.verify(self.db,"secours","second-password"))
        users.change(self.db,"enable","secours")
        self.assertIsNone(users.current(self.db,session))
        users.change(self.db,"rename","secours","backup")
        users.change(self.db,"passwd","backup","changed-password")
        self.assertIsNone(users.verify(self.db,"backup","second-password"))
        self.assertIsNotNone(users.verify(self.db,"backup","changed-password"))
        users.change(self.db,"delete","backup")
        self.assertEqual(self.db.execute("SELECT name FROM profile").fetchone()[0],"Personnel")
        self.assertIsNone(users.current(self.db,session))
