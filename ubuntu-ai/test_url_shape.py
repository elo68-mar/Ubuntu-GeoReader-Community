import unittest
import ubuntu_ai
from ubuntu_research_skills import _safe_reference_url

class UrlShapeTests(unittest.TestCase):
    def test_invalid_ports_are_rejected_by_both_validators(self):
        for url in ('https://example.com:99999/path', 'https://example.com:abc/path', 'http://example.com:-1/path'):
            with self.subTest(url=url):
                self.assertFalse(ubuntu_ai.safe_url(url))
                self.assertFalse(_safe_reference_url(url))

    def test_valid_ports_remain_accepted(self):
        for url in ('https://example.com/path', 'https://example.com:443/path'):
            with self.subTest(url=url):
                self.assertTrue(ubuntu_ai.safe_url(url))
                self.assertTrue(_safe_reference_url(url))
