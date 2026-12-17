import unittest
from .registry import display_identity


class ReferenceIdentityTests(unittest.TestCase):
    def test_multiple_listings(self):
        candidates = [{"name": "EXAMPLE CORP", "ticker": "EXAMPLE"},
                      {"name": "EXAMPLE CORP", "ticker": "EXAMPLEUSD"}]
        self.assertEqual(display_identity(candidates), ("EXAMPLE CORP", "EXAMPLE"))

    def test_ambiguous_names(self):
        self.assertEqual(display_identity([{"name":"ONE", "ticker":"X"},
                                           {"name":"TWO", "ticker":"X"}]), ("", ""))

    def test_unknown_display_ticker(self):
        self.assertEqual(display_identity([{"name":"EXAMPLE CORP", "ticker":"X"},
                                           {"name":"EXAMPLE CORP", "ticker":"Y"}]), ("EXAMPLE CORP", ""))

    def test_aliases_same_share_class(self):
        candidates = [{"name":"EXAMPLE FUND", "ticker":"EXF", "shareClassFIGI":"class1", "compositeFIGI":"c1"},
                      {"name":"EXAMPLE FUND", "ticker":"EXF", "shareClassFIGI":"class1", "compositeFIGI":"c2"},
                      {"name":"EXAMPLE FUND ETF", "ticker":"EXF", "shareClassFIGI":"class1", "compositeFIGI":"c3"}]
        self.assertEqual(display_identity(candidates), ("EXAMPLE FUND", "EXF"))
