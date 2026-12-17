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

    def test_issuer_prefix(self):
        from .enrichment import issuer_name
        self.assertEqual(issuer_name("AM PEA EXAMPLE ETF"), "Amundi")
        self.assertEqual(issuer_name("ISH DIV EXAMPLE"), "iShares")
        self.assertEqual(issuer_name("EXAMPLE AMUNDI"), "")

    def test_exact_entity(self):
        from .enrichment import exact_entity
        self.assertTrue(exact_entity("Example Inc",{"labels":{"en":{"value":"Example Inc."}}}))
        self.assertFalse(exact_entity("Example",{"labels":{"en":{"value":"Example Other"}}}))

    def test_brand_file_candidates(self):
        from .enrichment import brand_files
        self.assertTrue(brand_files("EXAMPLE UNKNOWN",False)==((),""))
        self.assertTrue(brand_files("AM PEA EXAMPLE ETF",True)[0])

    def test_license_metadata(self):
        from .enrichment import license_details
        self.assertIsNone(license_details({"LicenseShortName":{"value":"CC BY 4.0"}}))
        self.assertEqual(license_details({"LicenseShortName":{"value":"Public domain"}})[0],"Public domain")
        self.assertIsNotNone(license_details({"LicenseShortName":{"value":"CC BY-SA 4.0"},"Artist":{"value":"Example"},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by-sa/4.0/"}}))
