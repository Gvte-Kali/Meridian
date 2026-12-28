from decimal import Decimal as D
from datetime import date
import unittest
from portfolio.performance import metrics, xirr


class Performance(unittest.TestCase):
    def test_return(self):
        rows = [
            dict(day="2023-01-01", nav="100", flow="0", benchmark="100", cpi="100"),
            dict(
                day="2024-01-01",
                nav="160",
                flow="50",
                fees="2",
                dividends="3",
                benchmark="108",
                cpi="105",
            ),
        ]
        result = metrics(rows)
        self.assertEqual(result["capital"], 150)
        self.assertEqual(result["profit"], 10)
        self.assertEqual(result["gross"], 12)
        self.assertEqual(result["twr"], 10)
        self.assertEqual(result["xirr"], 10)
        self.assertEqual(result["real"], D("4.76"))
        self.assertEqual(result["benchmark"], 8)
        self.assertIsNone(result["volatility"])

    def test_drawdown(self):
        rows = [
            dict(
                day=f"2025-01-0{i}",
                nav=value,
                flow=flow,
                fees=None,
                dividends=None,
                benchmark=None,
                cpi=None,
            )
            for i, (value, flow) in enumerate(
                [("100", "0"), ("80", "0"), ("60", "-20")], 1
            )
        ]
        result = metrics(rows)
        self.assertEqual(result["drawdown"], -20)
        self.assertEqual(result["volatility"], D("14.14"))
        self.assertIsNone(result["gross"])
        self.assertIsNone(metrics(rows[:1]))
        self.assertIsNone(
            xirr([(date(2020 + i, 1, 1), D(v)) for i, v in enumerate([-1, 4, -3, 1])])
        )

    def test_scenarios(self):
        from portfolio.projection import compare_scenarios

        form = dict(
            years="1",
            inflation="10",
            initial_1="110",
            monthly_1="0",
            scenario_a="-10",
            scenario_b="0",
            scenario_c="10",
        )
        a, b, c = compare_scenarios(form)
        self.assertEqual(b["real"], 100)
        self.assertEqual(a["nominal"].quantize(D(".01")), 99)
        self.assertEqual(c["nominal"].quantize(D(".01")), 121)
        with self.assertRaises(ValueError):
            compare_scenarios(dict(form, scenario_a="-100"))

    def test_external_flows_and_separate_currencies(self):
        from portfolio.performance import attribution
        from portfolio.wealth import evolution

        rows = [dict(day="2025-01-01",nav="100",flow="100"),
                dict(day="2025-02-01",nav="160",flow="50"),
                dict(day="2025-03-01",nav="132",flow="-30")]
        a = attribution(rows)
        self.assertEqual((a["inflow"],a["outflow"],a["change"],a["profit"]),(50,30,32,12))
        self.assertIsNone(attribution(rows[:1]))
        history = [dict(currency=c,net=v,missing=m,recorded="2025-01-01")
                   for c,v,m in [("EUR","-10",1),("USD","10",0),("EUR","-12",0)]]
        chart, = evolution(history)
        self.assertEqual(chart["change"],2)
        self.assertTrue(chart["partial"])
        self.assertEqual(chart["low"],-12)


class PeriodTests(unittest.TestCase):
    def test_calendar_boundaries_and_period_change(self):
        from datetime import date
        from portfolio.wealth import chart_start, evolution
        self.assertEqual(chart_start(date(2024, 3, 31), 1), date(2024, 2, 29))
        self.assertEqual(chart_start(date(2024, 2, 29), 12), date(2023, 2, 28))
        history = [dict(currency="EUR", recorded="2025-01-0"+str(i), net=n, missing=0)
                   for i,n in [(3,"20"),(2,"15"),(1,"10")]]
        self.assertEqual(evolution(history)[0]["change"], 10)
