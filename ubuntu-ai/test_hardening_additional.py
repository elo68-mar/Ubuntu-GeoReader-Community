"""Additional offline tests of explicit consent and terminal safety."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import ubuntu_ai as u
import ubuntu_research_skills as skills


class HardeningTests(unittest.TestCase):
    def test_each_public_network_function_fails_closed(self):
        calls = [
            lambda consent: u.anthropic({}, 'dummy', allow_external=consent),
            lambda consent: u.search_web('synthetic', 'dummy', 'model', allow_external=consent),
            lambda consent: u.search_github('synthetic', allow_external=consent),
            lambda consent: u.synthesize('synthetic', [], 'dummy', 'model', allow_external=consent),
            lambda consent: u.research('synthetic', 'dummy', allow_external=consent),
            lambda consent: u.http_json('https://example.invalid', allow_external=consent),
        ]
        with patch.object(u, 'build_opener', side_effect=AssertionError('network boundary reached')):
            for consent in (False, None, 1, 'yes'):
                for call in calls:
                    with self.subTest(consent=consent, call=call):
                        with self.assertRaises(u.ResearchError):
                            call(consent)

    def test_terminal_escapes_removed_or_neutralized(self):
        for terminator in ('\x07', '\x1b\\'):
            text = '\x1b]8;;https://example.invalid' + terminator + 'click' + '\x1b]8;;' + terminator
            with self.subTest(terminator=repr(terminator)):
                self.assertEqual(u.terminal_text(text), 'click')
        for text in ('\x1b]unterminated', '\x9b31mred', '\x1b[2Jtext', '\u202eabc'):
            with self.subTest(text=repr(text)):
                result = u.terminal_text(text)
                self.assertFalse(any(ord(ch) < 32 or 127 <= ord(ch) <= 159 or ch == '\u202e' for ch in result))

    def test_skill_cli_escapes_untrusted_unicode_format_characters(self):
        payload = {'claims': [], 'evidence': [{'id': 'W\u202e1', 'url': 'https://example.invalid', 'title': 'Example', 'excerpt': 'text'}]}
        output = io.StringIO()
        with patch('sys.stdin', io.StringIO(json.dumps(payload))), contextlib.redirect_stdout(output):
            self.assertEqual(skills.main(), 0)
        self.assertNotIn('\u202e', output.getvalue())
        self.assertIn('\\u202e', output.getvalue())


if __name__ == '__main__':
    unittest.main()
