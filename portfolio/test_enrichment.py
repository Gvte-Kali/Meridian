import unittest
from .enrichment import resolve_batch
from unittest.mock import patch


class ResolutionTests(unittest.TestCase):
    def test_partial_results_and_warning(self):
        def request(url,payload,headers):
            mic=payload[0]["micCode"]
            if mic=="XETR":
                return [{"data":[{"ticker":"AAA","name":"Example A"}]}, {"error":"unknown"}]
            if mic=="XPAR":
                return [{"warning":"No identifier found."}]
            return [{"data":[{"ticker":"BBB","name":"Example B"}]}]
        with patch("portfolio.enrichment.VENUES",("XETR","XPAR","XAMS")):
            resolved, errors=resolve_batch(["AA","BB"],"",request,wait=lambda _:False)
        self.assertEqual(resolved,{"AA":("AAA","XETR","Example A"),"BB":("BBB","XAMS","Example B")})
        self.assertEqual(len(errors),1)

    def test_quota_preserves_success(self):
        def request(url,payload,headers):
            if payload[0]["micCode"]=="XETR":
                return [{"data":[{"ticker":"AAA","name":"Example A"}]}, {"warning":"No identifier found."}]
            raise ValueError("Fournisseur HTTP 429. Réessayer ultérieurement.")
        resolved, errors=resolve_batch(["AA","BB"],"",request,wait=lambda _:False)
        self.assertEqual(set(resolved),{"AA"})
        self.assertIn("429",errors[0])
