import unittest
from .logodev import valid_key,asset_url

class LogoDevTests(unittest.TestCase):
    def test_key(self):
        self.assertTrue(valid_key("sk_example"))
        self.assertFalse(valid_key("pk_example"))
    def test_download_url(self):
        self.assertIn("format=png",asset_url("https://img.logo.dev/assets/example"))
        for url in ("http://img.logo.dev/assets/a","https://example.com/assets/a","https://img.logo.dev@evil.test/assets/a"):
            with self.assertRaises(ValueError):
                asset_url(url)
