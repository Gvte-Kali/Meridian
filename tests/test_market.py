import sqlite3
import unittest
from datetime import date
from portfolio import market


class Market(unittest.TestCase):
    def test_series(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        market.migrate(db)
        row = dict(
            date="2024-01-02",
            close="12",
            high="14",
            low="10",
            volume="100",
            adjusted_close="6",
        )
        for mic in ("XPAR", "XETR", "XPAR"):
            market.eod_bars(db, "TEST", "T", mic, [row], "2024-01-03", date(2024, 1, 3))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM market_bar").fetchone()[0], 4)
        self.assertEqual(
            db.execute(
                "SELECT close,high FROM market_bar WHERE basis='Ajusté'"
            ).fetchone(),
            ("6", None),
        )
        with self.assertRaises(ValueError):
            market.record(
                db,
                "TEST",
                "Demo",
                "T",
                "XPAR",
                "Brut",
                "2024-01-02",
                dict(row, close="NaN"),
                "2024-01-03",
            )

    def test_indicators(self):
        from portfolio.indicators import indicators
        from decimal import Decimal as D

        rows = [
            dict(close=str(i), volume=str(i), high=str(i + 1), low=str(i - 1))
            for i in range(1, 201)
        ]
        result = indicators(rows)
        self.assertEqual(result["RSI 14"], 100)
        self.assertEqual(result["EMA 200"], D("100.5"))
        self.assertEqual(result["EMA 50"], D("175.5"))
        self.assertEqual(result["Donchian haut"], 201)
        self.assertEqual(result["Donchian bas"], 180)
        self.assertEqual(result["Volume moyen 20"], D("190.5"))
        self.assertEqual(indicators(rows[::-1])["RSI 14"], 0)
        self.assertIsNone(indicators(rows[:5])["Bollinger haute"])
        flat = indicators([dict(rows[0], high=None)] * 20)
        self.assertIsNone(flat["Donchian haut"])
        self.assertIsNone(flat["RSI 14"])
        self.assertEqual(flat["Bollinger basse"], 1)
