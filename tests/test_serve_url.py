import unittest
from portfolio.serve_url import urls


class ServeTests(unittest.TestCase):
    def test_select_local_proxy_only(self):
        data = {"TCP": {"443": {"HTTPS": True}, "8080": {"HTTP": True}},
                "Web": {"test.example:443": {"Handlers": {
                    "/app/": {"Proxy": "http://127.0.0.1:8090"},
                    "/other": {"Proxy": "http://localhost:8091"},
                    "/foreign": {"Proxy": "http://other.example:8090"},
                    "/static": {"Path": "/tmp"}}},
                    "test.example:8080": {"Handlers": {"/": {"Proxy": "http://localhost:8090/"}}}}}
        self.assertEqual(urls(data, 8090), ["http://test.example:8080/", "https://test.example/app/"])
        self.assertEqual(urls(data, 809), [])
