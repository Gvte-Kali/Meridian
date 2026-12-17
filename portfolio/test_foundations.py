import sqlite3
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

from portfolio.resale import exit_prices


class Foundations(unittest.TestCase):
    def prices(self, **changes):
        args = {
            "cost": D(101),
            "held": D(10),
            "sold": D(10),
            "fee": D(1),
            "tick": D(".01"),
        }
        return exit_prices(**(args | changes))

    def test_exact_break_even(self):
        prices = self.prices(goal=D(10))
        self.assertEqual(
            (prices.break_even, prices.profitable, prices.target),
            (D("10.20"), D("10.21"), D("11.20")),
        )

    def test_partial(self):
        prices = self.prices(sold=D("2.5"), rate=D(".01"), tick=D(".05"))
        self.assertEqual(prices.break_even, D("10.65"))
        self.assertEqual(prices.profitable, prices.break_even)

    def test_adjacent_ticks(self):
        for quantity in ("0.0000000001", "0.5", "1", "3", "7", "10"):
            for increment in ("0.0001", "0.01", "0.05", "1"):
                tick, sold = D(increment), D(quantity)
                result = self.prices(sold=sold, tick=tick, rate=D(".002"), goal=D(5))

                def gain(price, sold=sold):
                    return price * sold * D(".998") - 1 - D("10.1") * sold

                self.assertLess(gain(result.break_even - tick), 0)
                self.assertGreaterEqual(gain(result.break_even), 0)
                self.assertLessEqual(gain(result.profitable - tick), 0)
                self.assertGreater(gain(result.profitable), 0)
                self.assertLess(gain(result.target - tick), 5)
                self.assertGreaterEqual(gain(result.target), 5)

    def test_invalid(self):
        for args in (
            {"sold": D(11)},
            {"rate": D(1)},
            {"cost": 1.2},
            {"tick": D(0)},
            {"fee": D("NaN")},
        ):
            with self.assertRaises(ValueError):
                self.prices(**args)

    def test_sqlite_copy(self):
        sample = "1234567890.1234567890"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.sqlite"
            with sqlite3.connect(":memory:") as source:
                source.execute("CREATE TABLE sample (quantity TEXT NOT NULL)")
                source.execute("INSERT INTO sample VALUES (?)", (sample,))
                source.commit()
                destination = sqlite3.connect(path)
                source.backup(destination)
                destination.close()
            source.close()
            restored = sqlite3.connect(path)
            self.assertEqual(
                restored.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
            self.assertEqual(
                restored.execute("SELECT quantity FROM sample").fetchone(), (sample,)
            )
            restored.close()
