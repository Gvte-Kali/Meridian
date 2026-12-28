import unittest
from datetime import date
from unittest.mock import patch
from contextlib import closing
import tempfile
from pathlib import Path
from portfolio import plans, admin


class Plans(unittest.TestCase):
    def test_calendar(self):
        plan = dict(starts="2024-01-31", ends=None)
        for freq, count in zip(plans.FREQUENCIES, (4, 2, 1, 0)):
            values = list(
                plans.dates(
                    dict(plan, frequency=freq), date(2024, 2, 1), date(2024, 2, 29)
                )
            )
            self.assertEqual(len(values), count)
            if freq == "Hebdomadaire":
                self.assertEqual(
                    values, ["2024-02-07", "2024-02-14", "2024-02-21", "2024-02-28"]
                )

    def test_plan_and_fill(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.multiple(admin, ROOT=root, DB=root / "portfolio.sqlite"):
                admin.initialize()
                with closing(admin.connect()) as db, db:
                    db.execute(
                        "INSERT INTO instrument(isin,name) VALUES ('TEST','Test')"
                    )
                    form = dict(
                        scope_profile="1",
                        kind="Programmé",
                        frequency="Mensuel",
                        book="1",
                        isin="TEST",
                        amount="10",
                        enabled="yes",
                        starts="2024-01-31",
                    )
                    plans.save(db, 1, dict(form, action="saving_create"))
                    now = date(2024, 2, 1)
                    self.assertEqual(plans.view(db, 1, now)["plans"][0]["year"], 120)
                    order = dict(
                        book=1,
                        isin="TEST",
                        kind="Programmé",
                        currency="EUR",
                        date="2024-02-28",
                    )
                    link = dict(
                        form,
                        action="saving_link",
                        uid="fake",
                        plan="1",
                        due="2024-02-29",
                    )
                    with patch.object(plans, "purchases", return_value={"fake": order}):
                        plans.save(db, 1, link)
                        with self.assertRaises(ValueError):
                            plans.save(db, 1, link)
                        current = plans.view(db, 1, now)["plans"][0]
                        self.assertEqual(current["month"], 0)
                        self.assertEqual(current["next_due"], "2024-03-31")
                        self.assertFalse(
                            plans.eligible(dict(order, kind="Saveback"), order, now)
                        )
                    plans.save(
                        db,
                        1,
                        dict(form, action="saving_change", plan="1", enabled="no"),
                    )
                    current = plans.view(db, 1, now)["plans"][0]
                    self.assertEqual(len(current["history"]), 2)
                    self.assertEqual(current["year"], 0)
                    self.assertFalse(db.execute("SELECT * FROM orders").fetchall())
