"""Tests for the header analyzer. Run with: python -m unittest -v"""

import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

import requests

from header_analyzer import analyze_headers, normalize_url

ALL_HEADERS = {
    'Content-Security-Policy': "default-src 'self'",
    'Strict-Transport-Security': 'max-age=31536000',
    'X-Frame-Options': 'DENY',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=()',
}


def fake_response(url, headers):
    response = requests.Response()
    response.status_code = 200
    response.url = url
    response.headers.update(headers)
    return response


def run(url, side_effect):
    out = io.StringIO()
    with mock.patch('header_analyzer.requests.get', side_effect=side_effect) as get, redirect_stdout(out):
        analyze_headers(url)
    return out.getvalue(), get


class NormalizeUrlTests(unittest.TestCase):
    def test_adds_https(self):
        self.assertEqual(normalize_url('example.com'), 'https://example.com')

    def test_keeps_existing_scheme(self):
        self.assertEqual(normalize_url('http://example.com'), 'http://example.com')
        self.assertEqual(normalize_url('https://example.com'), 'https://example.com')


class AnalyzeHeadersTests(unittest.TestCase):
    def test_all_headers_present(self):
        output, _ = run('example.com', [fake_response('https://example.com/', ALL_HEADERS)])
        self.assertNotIn('[MISSING]', output)
        self.assertIn('Baseline security headers are present', output)

    def test_lowercase_names_count_as_present(self):
        lower = {name.lower(): value for name, value in ALL_HEADERS.items()}
        output, _ = run('example.com', [fake_response('https://example.com/', lower)])
        self.assertNotIn('[MISSING]', output)

    def test_reports_missing_headers(self):
        output, _ = run('example.com', [fake_response('https://example.com/', {'X-Frame-Options': 'DENY'})])
        self.assertIn('[OK] X-Frame-Options', output)
        self.assertIn('[MISSING] Content-Security-Policy', output)
        self.assertIn('5 recommended security headers are missing', output)

    def test_falls_back_to_http(self):
        output, get = run('example.com', [
            requests.exceptions.SSLError('bad certificate'),
            fake_response('http://example.com/', {}),
        ])
        self.assertEqual(get.call_args_list[1].args[0], 'http://example.com')
        self.assertIn('Analyzing headers for: http://example.com', output)
        self.assertIn('Final response is not HTTPS', output)

    def test_exits_when_both_attempts_fail(self):
        error = requests.exceptions.ConnectionError('no route')
        with self.assertRaises(SystemExit):
            run('example.com', [error, error])


if __name__ == '__main__':
    unittest.main()
