import unittest
from decimal import Decimal as D
from .dashboard import asset_summary,allocation

class PieSelectionTests(unittest.TestCase):
    def test_logo_and_distinct_ids(self):
        rows=[dict(name="Example",quantity=D(1),value=D(10),logo="/logos/example",isin="EXAMPLE",ticker="EX") for _ in range(10)]
        result=asset_summary(rows)
        self.assertEqual(len({x["slice_id"] for x in result["entries"]}),10)
        self.assertEqual(result["entries"][0]["logo"],"/logos/example")
        self.assertTrue(any(x["dx"] or x["dy"] for x in result["entries"]))
    def test_full_circle(self):
        x=allocation([dict(label="A",value=D(10))])["entries"][0]
        self.assertEqual((x["dx"],x["dy"]),(0,0))
    def test_missing(self):
        x=allocation([dict(label="A",value=None)])["entries"][0]
        self.assertEqual(x["path"],"")
