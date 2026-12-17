import unittest
from decimal import Decimal as D
from .projection import project_plan

class ProjectionTests(unittest.TestCase):
    def plan(self,rate="0",inflation="0",years="2",monthly="100"):
        return project_plan([dict(id=1,name="Example",kind="PEA")],dict(years=years,inflation=inflation,capital_goal="0",initial_1="1000",monthly_1=monthly,rate_1=rate))
    def test_zero(self):
        r=self.plan()
        self.assertEqual(r["final"]["nominal"],D(3400))
        self.assertEqual(r["final"]["real"],D(3400))
    def test_compounding(self):
        r=self.plan(rate="10",monthly="0")
        self.assertAlmostEqual(r["final"]["nominal"],D(1210),places=20)
    def test_inflation(self):
        r=self.plan(inflation="2")
        self.assertAlmostEqual(r["final"]["real"],D(3400)/D("1.02")**2,places=20)
    def test_negative(self):
        self.assertAlmostEqual(self.plan(rate="-10",monthly="0")["final"]["nominal"],D(810),places=20)
    def test_invalid(self):
        for value in ("NaN","-100","101"):
            with self.assertRaises(ValueError):
                self.plan(rate=value)
    def test_multiple(self):
        books=[dict(id=1,name="A",kind="CTO"),dict(id=2,name="B",kind="PEA")]
        r=project_plan(books,dict(years="1",inflation="0",capital_goal="0",initial_1="100",monthly_1="10",rate_1="0",initial_2="200",monthly_2="20",rate_2="0"))
        self.assertEqual(r["final"]["nominal"],D(660))
        self.assertEqual(sum(p["balance"] for p in r["plans"]),D(660))
