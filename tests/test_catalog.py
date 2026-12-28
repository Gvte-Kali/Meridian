import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from portfolio import admin, catalog, registry
from portfolio.ledger import valid_isin


class Catalog(unittest.TestCase):
    def test_listings_and_watch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.multiple(admin, ROOT=root, DB=root / "portfolio.sqlite"):
                admin.initialize()
                with closing(admin.connect()) as db, db:
                    db.execute("INSERT INTO profile(name) VALUES ('Test')")
                    code = next(
                        "FR000000000" + str(i)
                        for i in range(10)
                        if valid_isin("FR000000000" + str(i))
                    )
                    registry.add_instrument(db, code, "Test")
                    form = dict(
                        isin=code, scope_profile="1", action="watch", follow="yes"
                    )
                    catalog.save(db, 1, form)
                    catalog.save(db, 1, form)
                    for mic in ("XPAR", "XETR"):
                        catalog.save(
                            db,
                            1,
                            dict(
                                form,
                                action="market_listing",
                                mic=mic,
                                currency="EUR",
                                provider="Test",
                                symbol="TEST",
                            ),
                        )
                    facts = dict(
                        form,
                        action="instrument_fact",
                        asset="ETF",
                        pea="Oui",
                        checked="",
                        evidence="",
                        sector="",
                        country="",
                        benchmark="",
                    )
                    with self.assertRaises(ValueError):
                        catalog.save(db, 1, facts)
                    catalog.save(
                        db,
                        1,
                        dict(facts, checked="2025-01-01", evidence="Exemple fictif"),
                    )
                    self.assertEqual(catalog.view(db, 1)["watch"], [code])
                    self.assertFalse(catalog.view(db, 2)["watch"])
                    self.assertEqual(len(catalog.view(db, 2)["markets"][code]), 2)
                    self.assertEqual(catalog.view(db, 2)["facts"][code]["pea"], "Oui")
                    self.assertFalse(
                        db.execute("SELECT * FROM quote_listing").fetchall()
                    )
