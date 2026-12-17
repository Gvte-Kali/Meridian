import unittest
from pathlib import Path
from jinja2 import Environment


class TemplateSyntaxTests(unittest.TestCase):
    def test_index_template_syntax(self):
        path = Path(__file__).with_name("index.html")
        Environment().parse(path.read_text(encoding="utf-8"))
