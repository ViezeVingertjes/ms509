"""Check both static pages and the helper without opening a socket."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

import local_ui

DOCS = Path(__file__).resolve().parents[1] / 'docs'
POLICY = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
          "connect-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'")
GUARD = ("if (window.top !== window.self) { document.body.textContent = "
         "'Open this page directly.'; throw Error('framed') }")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.policies = []
        self.inline = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta' and attrs.get('http-equiv', '').lower() == 'content-security-policy':
            self.policies.append(attrs.get('content'))
        if tag == 'style' or 'style' in attrs or (tag == 'script' and not attrs.get('src')):
            self.inline.append(self.get_starttag_text())


class SiteTests(unittest.TestCase):
    def test_csp(self):
        for name, script in [('index', 'app'), ('reports', 'reports')]:
            with self.subTest(page=name):
                page = Page()
                page.feed((DOCS / f'{name}.html').read_text())
                self.assertEqual(page.policies, [POLICY])
                self.assertEqual(page.inline, [])
                self.assertTrue((DOCS / f'{script}.mjs').read_text().startswith(GUARD))
        self.assertEqual(local_ui.CSP, POLICY + "; frame-ancestors 'none'")
